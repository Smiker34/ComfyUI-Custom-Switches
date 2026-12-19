import torch
import os
import random
import comfy.samplers
import comfy.utils
from nodes import KSampler, CLIPTextEncode


MAX_STYLE_PAIRS = 64
MAX_LATENT_SLOTS = 32
MAX_EXTENDER_SLOTS = 8

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
TAGS_DIR = os.path.join(PLUGIN_DIR, "prompt_tags")
PROMPT_LIST = "PROMPT_LIST"


def get_all_tag_paths():
    if not os.path.exists(TAGS_DIR):
        os.makedirs(TAGS_DIR)
        return []
    
    result = []
    for item in os.listdir(TAGS_DIR):
        item_path = os.path.join(TAGS_DIR, item)
        if os.path.isdir(item_path):
            for f in os.listdir(item_path):
                if f.endswith('.txt'):
                    result.append(f"{item}/{f}")
    
    return sorted(result)

def load_tags(path_with_category):
    if '/' not in path_with_category and '\\' not in path_with_category:
        full_path = os.path.join(TAGS_DIR, path_with_category)
    else:
        full_path = os.path.join(TAGS_DIR, path_with_category.replace('\\', '/'))
    
    if not os.path.exists(full_path):
        print(f"[PromptExtender] File not found: {full_path}")
        return []
    
    with open(full_path, 'r', encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip()]

def parse_names(text):
    return [
        line.strip()
        for line in str(text).splitlines()
        if line.strip()
    ]

def join_prompts(base, addition):
    base = str(base).rstrip(" ,")
    addition = str(addition).lstrip(" ,")
    if not base:
        return addition
    if not addition:
        return base
    return f"{base}, {addition}"


class StyleSwitch:
    @classmethod
    def INPUT_TYPES(cls):
        required = {
            "style": ("STRING", {
                "default": "Style 1"
            }),
            "style_names": ("STRING", {
                "multiline": True,
                "default": "Style 1\nStyle 2\nStyle 3"
            }),
        }

        optional = {}

        for i in range(1, MAX_STYLE_PAIRS + 1):
            optional[f"model_{i:02d}"] = ("MODEL", {"optional": True, "lazy": True})
            optional[f"clip_{i:02d}"] = ("CLIP", {"optional": True, "lazy": True})

        return {
            "required": required,
            "optional": optional
        }

    RETURN_TYPES = ("MODEL", "CLIP")
    RETURN_NAMES = ("MODEL", "CLIP")
    FUNCTION = "switch"
    CATEGORY = "Custom_switch/switch"

    def check_lazy_status(self, style, style_names, **kwargs):
        names = parse_names(style_names)

        if style not in names:
            return []

        index = names.index(style) + 1
        model_name = f"model_{index:02d}"

        needed = []

        if kwargs.get(model_name) is None:
            needed.append(model_name)

        return needed

    def switch(self, style, style_names, **kwargs):
        names = parse_names(style_names)

        if not names:
            raise ValueError("Style Switch: style_names is empty.")

        if len(names) != len(set(names)):
            raise ValueError(
                "Style Switch: style names must be unique. "
                "Check style_names field."
            )

        if style not in names:
            raise ValueError(
                f"Style Switch: selected style '{style}' "
                f"is not in style_names: {names}"
            )

        index = names.index(style) + 1

        if index > MAX_STYLE_PAIRS:
            raise ValueError(
                f"Style Switch: too many styles. "
                f"Max is {MAX_STYLE_PAIRS}."
            )

        model_name = f"model_{index:02d}"
        clip_name = f"clip_{index:02d}"

        model = kwargs.get(model_name)
        clip = kwargs.get(clip_name)

        if model is None:
            raise ValueError(
                f"Style Switch: style '{style}' selected, "
                f"but {model_name} is not connected."
            )

        return (model, clip)

class DetailerGate:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "enable": ("BOOLEAN", {"default": True}),
            }
        }

    RETURN_TYPES = ("IMAGE", "IMAGE", "BOOLEAN")
    RETURN_NAMES = ("TO_DETAILER", "ORIGINAL", "ENABLE")
    FUNCTION = "gate"
    CATEGORY = "Custom_switch/detailer"

    def gate(self, image, enable):
        if enable:
            return (image, image, enable)
        else:
            dummy = torch.zeros((1, 64, 64, 3), dtype=image.dtype, device=image.device)
            return (dummy, image, enable)


class DetailerMerge:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "original_image": ("IMAGE",),
                "processed_image": ("IMAGE",),
                "enable": ("BOOLEAN", {"default": True}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("IMAGE",)
    FUNCTION = "merge"
    CATEGORY = "Custom_switch/detailer"

    def merge(self, original_image, processed_image, enable):
        if enable:
            return (processed_image,)
        else:
            return (original_image,)


class LatentesSwitch:
    @classmethod
    def INPUT_TYPES(cls):
        required = {
            "latent_name": ("STRING", {"default": "Latent 1"}),
            "latent_names": ("STRING", {
                "multiline": True,
                "default": "Latent 1\nLatent 2\nLatent 3"
            }),
        }
        optional = {}
        for i in range(1, MAX_LATENT_SLOTS + 1):
            optional[f"latent_{i:02d}"] = ("LATENT", {"optional": True, "lazy": True})
        return {"required": required, "optional": optional}

    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("LATENT",)
    FUNCTION = "switch"
    CATEGORY = "Custom_switch/switch"

    def check_lazy_status(self, latent_name, latent_names, **kwargs):
        names = parse_names(latent_names)
        if latent_name not in names:
            return []
        index = names.index(latent_name) + 1
        key = f"latent_{index:02d}"
        if kwargs.get(key) is None:
            return [key]
        return []

    def switch(self, latent_name, latent_names, **kwargs):
        names = parse_names(latent_names)
        if not names:
            raise ValueError("Latentes Switch: latent_names is empty.")
        if len(names) != len(set(names)):
            raise ValueError("Latentes Switch: names must be unique.")
        if latent_name not in names:
            raise ValueError(f"Latentes Switch: '{latent_name}' not in latent_names: {names}")
        index = names.index(latent_name) + 1
        if index > MAX_LATENT_SLOTS:
            raise ValueError(f"Latentes Switch: too many slots. Max is {MAX_LATENT_SLOTS}.")
        key = f"latent_{index:02d}"
        latent = kwargs.get(key)
        if latent is None:
            raise ValueError(f"Latentes Switch: '{latent_name}' selected, but {key} is not connected.")
        return (latent,)


class PromptListInit:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt": ("STRING", {
                    "multiline": True,
                    "default": "1girl, solo, character_name"
                }),
            }
        }

    RETURN_TYPES = (PROMPT_LIST,)
    RETURN_NAMES = ("prompts",)
    FUNCTION = "init_list"
    CATEGORY = "Custom_switch/prompt"

    def init_list(self, prompt):
        prompts = [p.strip() for p in prompt.splitlines() if p.strip()]
        if not prompts:
            prompts = [prompt.strip()]
        return (prompts,)


class PromptExtender:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompts": (PROMPT_LIST,),
                "tags_file": (get_all_tag_paths(),),
                "mode": (["random", "expand"], {"default": "expand"}),
                "enable": ("BOOLEAN", {"default": True}),
            }
        }

    RETURN_TYPES = (PROMPT_LIST,)
    RETURN_NAMES = ("prompts",)
    FUNCTION = "extend"
    CATEGORY = "Custom_switch/prompt"

    def extend(self, prompts, tags_file, mode, enable):
        if not enable:
            print(f"[PromptExtender] Disabled, passing through {len(prompts)} prompts")
            return (prompts,)
        tags = load_tags(tags_file)
        if not tags:
            print(f"[PromptExtender] Warning: No tags found in {tags_file}")
            return (prompts,)
        result = []
        if mode == "random":
            for prompt in prompts:
                tag = random.choice(tags)
                result.append(join_prompts(prompt, tag))
        else:
            for prompt in prompts:
                for tag in tags:
                    result.append(join_prompts(prompt, tag))
        print(f"[PromptExtender] {mode}: {len(prompts)} → {len(result)} prompts (file: {tags_file})")
        return (result,)


class PromptListOutput:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompts": (PROMPT_LIST,),
            }
        }

    RETURN_TYPES = ()
    OUTPUT_NODE = True
    FUNCTION = "output"
    CATEGORY = "Custom_switch/prompt"

    def output(self, prompts):
        print(f"\n{'='*60}")
        print(f"[PromptExtender] Total: {len(prompts)} prompts")
        print('='*60)
        for i, prompt in enumerate(prompts, 1):
            print(f"{i:3d}. {prompt}")
        print('='*60 + '\n')
        return {}


class PromptListKSampler:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompts": (PROMPT_LIST,),
                "model": ("MODEL",),
                "clip": ("CLIP",),
                "negative": ("CONDITIONING",),
                "latent_image": ("LATENT",),
                "seed": ("INT", {"default": 0, "min": 0, "max": 0xffffffffffffffff}),
                "steps": ("INT", {"default": 20, "min": 1, "max": 10000}),
                "cfg": ("FLOAT", {"default": 7.0, "min": 0.0, "max": 100.0, "step": 0.1, "round": 0.01}),
                "sampler_name": (comfy.samplers.KSampler.SAMPLERS,),
                "scheduler": (comfy.samplers.KSampler.SCHEDULERS,),
                "denoise": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01}),
            },
            "optional": {
                "seed_variation": (["fixed", "increment", "random"], {"default": "increment"}),
            }
        }

    RETURN_TYPES = ("LATENT", "INT")
    RETURN_NAMES = ("latents", "count")
    FUNCTION = "sample"
    CATEGORY = "Custom_switch/prompt"

    def sample(self, prompts, model, clip, negative, latent_image,
               seed, steps, cfg, sampler_name, scheduler, denoise,
               seed_variation="increment"):

        if not prompts:
            raise ValueError("PromptListKSampler: prompts list is empty.")

        total = len(prompts)
        all_latents = []
        base_samples = latent_image["samples"]
        
        ksampler = KSampler()
        clip_text_encode = CLIPTextEncode()

        print(f"\n{'='*60}")
        print(f"[PromptListKSampler] Starting sequential sampling")
        print(f"Total prompts: {total} | Seed variation: {seed_variation}")
        print('='*60)

        for idx, prompt in enumerate(prompts, 1):
            print(f"\n[{idx}/{total}] Prompt: {prompt[:80]}...")

            if not isinstance(prompt, str):
                print(f"[PromptListKSampler] WARNING: prompt is not a string: {type(prompt)}")
                prompt = str(prompt)

            if seed_variation == "fixed":
                current_seed = seed
            elif seed_variation == "increment":
                current_seed = seed + (idx - 1)
            else:
                current_seed = random.randint(0, 0xffffffffffffffff)

            current_positive = clip_text_encode.encode(clip, prompt)[0]

            current_latent = {"samples": base_samples.clone()}

            result = ksampler.sample(
                model,
                current_seed,
                steps,
                cfg,
                sampler_name,
                scheduler,
                current_positive,
                negative,
                current_latent,
                denoise=denoise
            )

            samples_dict = result[0]
            samples_tensor = samples_dict["samples"]

            all_latents.append(samples_tensor)
            print(f"[{idx}/{total}] ✓ Done (seed={current_seed})")

            del current_positive, current_latent, samples_dict
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        if all_latents:
            final_latents = torch.cat(all_latents, dim=0)
        else:
            final_latents = torch.zeros((1, 4, 64, 64))

        print(f"\n{'='*60}")
        print(f"[PromptListKSampler] Done! {total} latents generated")
        print('='*60 + '\n')

        return ({"samples": final_latents}, total)


class MultiPromptExtender:
    
    @classmethod
    def INPUT_TYPES(cls):
        all_paths = get_all_tag_paths()
        
        required = {
            "prompts": (PROMPT_LIST,),
        }
        
        optional = {}
        
        for i in range(1, MAX_EXTENDER_SLOTS + 1):
            optional[f"tags_file_{i}"] = (all_paths,)
            optional[f"mode_{i}"] = (["random", "expand"], {"default": "random"})
            optional[f"enable_{i}"] = ("BOOLEAN", {"default": True})
        
        return {
            "required": required,
            "optional": optional
        }

    RETURN_TYPES = (PROMPT_LIST,)
    RETURN_NAMES = ("prompts",)
    FUNCTION = "extend_multi"
    CATEGORY = "Custom_switch/prompt"

    def extend_multi(self, prompts, **kwargs):
        current_prompts = list(prompts)
        
        print(f"\n[MultiPromptExtender] Starting with {len(current_prompts)} prompts")
        
        for slot_idx in range(1, MAX_EXTENDER_SLOTS + 1):
            tags_file = kwargs.get(f"tags_file_{slot_idx}")
            
            if not tags_file:
                continue
            
            mode = kwargs.get(f"mode_{slot_idx}", "random")
            enable = kwargs.get(f"enable_{slot_idx}", True)
            
            if not enable:
                print(f"  Slot {slot_idx}: disabled, skipping")
                continue
            
            tags = load_tags(tags_file)
            if not tags:
                print(f"  Slot {slot_idx}: no tags in {tags_file}, skipping")
                continue
            
            new_prompts = []
            if mode == "random":
                for prompt in current_prompts:
                    tag = random.choice(tags)
                    new_prompts.append(join_prompts(prompt, tag))
            else:
                for prompt in current_prompts:
                    for tag in tags:
                        new_prompts.append(join_prompts(prompt, tag))
            
            print(f"  Slot {slot_idx}: {tags_file} ({mode}) — {len(current_prompts)} → {len(new_prompts)}")
            current_prompts = new_prompts
        
        print(f"[MultiPromptExtender] Final: {len(current_prompts)} prompts\n")
        return (current_prompts,)


NODE_CLASS_MAPPINGS = {
    "StyleSwitch": StyleSwitch,
    "DetailerGate": DetailerGate,
    "DetailerMerge": DetailerMerge,
    "LatentesSwitch": LatentesSwitch,
    "PromptListInit": PromptListInit,
    "PromptExtender": PromptExtender,
    "PromptListOutput": PromptListOutput,
    "PromptListKSampler": PromptListKSampler,
    "MultiPromptExtender": MultiPromptExtender,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "StyleSwitch": "Style Switch",
    "DetailerGate": "Detailer Gate (Input)",
    "DetailerMerge": "Detailer Merge (Output)",
    "LatentesSwitch": "Latentes Switch",
    "PromptListInit": "Prompt List Init",
    "PromptExtender": "Prompt Extender",
    "PromptListOutput": "Prompt List Output",
    "PromptListKSampler": "Prompt List KSampler",
    "MultiPromptExtender": "Multi Prompt Extender",
}

WEB_DIRECTORY = "./web"