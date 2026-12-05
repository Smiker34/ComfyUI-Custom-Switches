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

---

Max inputs: 64 for Style Switch, 32 for Latent Switch. You can change these in `__init__.py`.
