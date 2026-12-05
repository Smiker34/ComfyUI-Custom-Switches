import torch


MAX_STYLE_PAIRS = 64
MAX_LATENT_SLOTS = 32


def parse_names(text):
    return [
        line.strip()
        for line in str(text).splitlines()
        if line.strip()
    ]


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
    CATEGORY = "custom/switch"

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
    CATEGORY = "custom/detailer"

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
    CATEGORY = "custom/detailer"

    def merge(self, original_image, processed_image, enable):
        if enable:
            return (processed_image,)
        else:
            return (original_image,)

MAX_LATENT_SLOTS = 32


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
    CATEGORY = "custom/sampler"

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


NODE_CLASS_MAPPINGS = {
    "StyleSwitch": StyleSwitch,
    "DetailerGate": DetailerGate,
    "DetailerMerge": DetailerMerge,
    "LatentesSwitch": LatentesSwitch,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "StyleSwitch": "Style Switch",
    "DetailerGate": "Detailer Gate (Input)",
    "DetailerMerge": "Detailer Merge (Output)",
    "LatentesSwitch": "Latentes Switch",
}

WEB_DIRECTORY = "./web"