# ComfyUI Custom Switches

Custom nodes for ComfyUI that let you switch between objects. Made primarily for SubGraphs.

Currently available:

## Style Switch

A LoRA switch. The node takes model/CLIP pairs (CLIP is optional). In the text field you can name each pair: every line corresponds to the connection order. Below that, you pick the pair you want to send to the output.

The idea: you can connect either individual LoRA nodes or grouped LoRAs (e.g. a style). After that, instead of constantly rewiring and toggling, you just select the one you need.

## Latent Switch

Identical to the previous one, but works with latent inputs/outputs.

Useful when you need to generate at different sizes but don't want to keep editing the values by hand. Just connect different configurations to the node and pick the one you want.

## Detailer Switch (Gate/Merge)

Originally built for the ImpactPack detailer. Comes as two nodes: Gate and Merge.

Gate takes an image and an "enabled" value. The outputs are labeled: "to detailer" goes into the detailer and then connects to Merge's "processed image"; "original" and "enabled" go straight to the corresponding inputs.

How it works: when Gate is enabled, it passes the original image to the detailer, which processes it, and Merge forwards the result. When disabled, it feeds the detailer a 64×64 black square that the detailer processes instantly, while Merge passes the original image through unchanged.

## Prompt Extender Nodes

A set of nodes for prompt randomization and batch image generation.

### Prompt List Init

The starting node. Converts text into a list of prompts that other nodes work with. Enter (or connect) your base prompt here.

### Prompt Extender

The main node that extends prompts with tags.

Before using, add tag files to the `prompt_tags` folder. You can organize them in subfolders — that works too. Tags are read line by line: each line = one tag (or tag set).

File examples:

Single tags:
happy
sad
shy

Tag sets (inserted as a whole):
happy, smile, closed eyes
sad, tears
shy, blush, covering own face

Node parameters:

- **tags_file** — select the tag file
- **mode**:
  - `random` — adds one random tag to each prompt
  - `expand` — creates combinations: each prompt × each tag
- **enable** — bypass, useful when used inside Multi Prompt Extender

Example of `expand` mode:

Input list:

```text
girl
boy
```

Tag file:

```text
happy
sad
shy
```

Result:

```text
girl, happy
girl, sad
girl, shy
boy, happy
boy, sad
boy, shy
```

Each subsequent `expand` multiplies the number of prompts.

### Multi Prompt Extender

A bundled version of Prompt Extender. Instead of multiple nodes, use one with configurable slots (up to 8). Each slot is a separate extender with its own tag file and mode. The `+ Add Slot` button adds a slot, `× Slot N` removes that slot and all after it.

### Prompt List Output

A debug node that prints the final prompt list to the console. Handy for checking what's going through the pipeline.

### Prompt List KSampler

Works like the standard KSampler, but processes prompts sequentially instead of in parallel. The default KSampler tends to freeze with large prompt lists — this one just takes each prompt one by one.

Extra parameter **seed_variation**:

- `fixed` — same seed for all prompts
- `increment` — seed increases by 1 for each prompt
- `random` — random seed for each prompt

Outputs a list of latents (one per prompt) and their count (if this is needed for something).

---

Max inputs: 64 for Style Switch, 32 for Latent Switch, 8 for Multi Prompt Extender. You can change these in `__init__.py`.
