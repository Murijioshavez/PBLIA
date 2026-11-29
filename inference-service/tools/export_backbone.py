"""Export the frozen ResNet-18 backbone (layer2 + layer3) to ONNX.

Run once, with PyTorch installed (it is NOT needed to serve or test):

    pip install torch torchvision onnx
    python tools/export_backbone.py

The service then runs the backbone with ONNX Runtime, which keeps the Docker
image small (~300 MB instead of ~1.5 GB with PyTorch) and starts fast on the
edge node.
"""

from pathlib import Path

import torch
from torchvision.models import ResNet18_Weights, resnet18

OUT = Path(__file__).resolve().parent.parent / "models" / "backbone" / "resnet18_l2l3.onnx"


class Backbone(torch.nn.Module):
    def __init__(self) -> None:
        super().__init__()
        net = resnet18(weights=ResNet18_Weights.IMAGENET1K_V1)
        self.stem = torch.nn.Sequential(net.conv1, net.bn1, net.relu, net.maxpool, net.layer1)
        self.layer2, self.layer3 = net.layer2, net.layer3

    def forward(self, x):
        f2 = self.layer2(self.stem(x))
        return f2, self.layer3(f2)


def main() -> None:
    model = Backbone().eval()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        model,
        torch.randn(1, 3, 384, 384),
        str(OUT),
        input_names=["image"],
        output_names=["layer2", "layer3"],
        dynamic_axes={"image": {2: "h", 3: "w"}, "layer2": {2: "h2", 3: "w2"}, "layer3": {2: "h3", 3: "w3"}},
        opset_version=17,
        dynamo=False,
    )
    print(f"exported {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
