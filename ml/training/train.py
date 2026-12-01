"""Train the damage-detection U-Net on synthetic damage.

Designed for a free Kaggle GPU (or Colab). Example, from ``ml/training``:

    python train.py --data-dir /kaggle/input/photos --epochs 30 --size 512

The best checkpoint is written to ``unet_damage.pt`` and can be uploaded to a
Hugging Face model repo and served by setting ``DETECTION_REPO_ID`` on the API.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader

from dataset import SyntheticDamageDataset, list_images, split_paths
from unet import UNet


def dice_loss(logits: torch.Tensor, target: torch.Tensor, eps: float = 1e-6) -> torch.Tensor:
    probability = torch.sigmoid(logits)
    intersection = (probability * target).sum(dim=(1, 2, 3))
    union = probability.sum(dim=(1, 2, 3)) + target.sum(dim=(1, 2, 3))
    dice = (2 * intersection + eps) / (union + eps)
    return 1 - dice.mean()


def iou_score(logits: torch.Tensor, target: torch.Tensor, threshold: float = 0.5) -> float:
    predicted = (torch.sigmoid(logits) > threshold).float()
    intersection = (predicted * target).sum().item()
    union = ((predicted + target) > 0).float().sum().item()
    return intersection / union if union else 1.0


def evaluate(model: torch.nn.Module, loader: DataLoader, device: torch.device) -> float:
    model.eval()
    scores: list[float] = []
    with torch.inference_mode():
        for batch in loader:
            images = batch["image"].to(device)
            masks = batch["mask"].to(device)
            scores.append(iou_score(model(images), masks))
    return float(np.mean(scores)) if scores else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the Vena damage U-Net")
    parser.add_argument("--data-dir", required=True, help="Folder of clean photographs")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--base", type=int, default=32)
    parser.add_argument("--severity", type=float, default=0.5)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--out", default="unet_damage.pt")
    parser.add_argument("--val-fraction", type=float, default=0.1)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"device: {device}")

    paths = list_images(args.data_dir)
    if not paths:
        raise SystemExit(f"No images found under {args.data_dir}")
    train_paths, val_paths = split_paths(paths, args.val_fraction)
    print(f"train images: {len(train_paths)}  val images: {len(val_paths)}")

    train_dataset = SyntheticDamageDataset(
        train_paths, size=args.size, length=max(len(train_paths), 256), severity=args.severity
    )
    val_dataset = SyntheticDamageDataset(
        val_paths, size=args.size, length=max(len(val_paths), 32), severity=args.severity, seed=999
    )
    train_loader = DataLoader(
        train_dataset, batch_size=args.batch_size, shuffle=True, num_workers=args.workers
    )
    val_loader = DataLoader(val_dataset, batch_size=1, shuffle=False, num_workers=args.workers)

    model = UNet(base=args.base).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")
    bce = torch.nn.BCEWithLogitsLoss()

    best_iou = 0.0
    for epoch in range(1, args.epochs + 1):
        train_dataset.set_epoch(epoch)
        model.train()
        running = 0.0
        started = time.perf_counter()

        for step, batch in enumerate(train_loader, start=1):
            images = batch["image"].to(device, non_blocking=True)
            masks = batch["mask"].to(device, non_blocking=True)

            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=device.type == "cuda"):
                logits = model(images)
                loss = bce(logits, masks) + dice_loss(logits, masks)

            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            running += loss.item()

            if step % 25 == 0:
                print(f"  epoch {epoch} step {step}/{len(train_loader)} loss {running / step:.4f}")

        scheduler.step()
        val_iou = evaluate(model, val_loader, device)
        minutes = (time.perf_counter() - started) / 60
        print(
            f"epoch {epoch}/{args.epochs} loss {running / max(1, len(train_loader)):.4f} "
            f"val_iou {val_iou:.3f} ({minutes:.1f} min)"
        )

        if val_iou > best_iou:
            best_iou = val_iou
            torch.save({"model": model.state_dict(), "val_iou": val_iou, "base": args.base}, args.out)
            print(f"  saved checkpoint -> {args.out} (best val_iou {best_iou:.3f})")

    print(f"done. best val IoU: {best_iou:.3f}. checkpoint: {Path(args.out).resolve()}")


if __name__ == "__main__":
    main()
