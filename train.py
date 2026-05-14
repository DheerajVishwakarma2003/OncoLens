"""
OncoLens — CNN Training Script
================================
Trains a binary cancer classifier (Benign vs. Malignant) using
transfer learning from MobileNetV2 as the base feature extractor.

Usage:
    python train.py --data_dir ./dataset --epochs 15 --batch_size 32

Expected dataset layout:
    dataset/
      train/
        benign/     (*.jpg / *.png)
        malignant/
      val/
        benign/
        malignant/
"""

import os
import argparse
import numpy as np
import matplotlib.pyplot as plt
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers

# ── Args ──────────────────────────────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--data_dir",   default="./dataset", type=str)
parser.add_argument("--epochs",     default=15,  type=int)
parser.add_argument("--finetune",   default=10,  type=int, help="Epochs for fine-tuning phase")
parser.add_argument("--batch_size", default=32,  type=int)
parser.add_argument("--img_size",   default=224, type=int)
parser.add_argument("--lr",         default=1e-3, type=float)
parser.add_argument("--output",     default="./models/cancer_model.keras", type=str)
args = parser.parse_args()

IMG_SIZE   = (args.img_size, args.img_size)
BATCH      = args.batch_size
AUTOTUNE   = tf.data.AUTOTUNE

os.makedirs(os.path.dirname(args.output), exist_ok=True)

# ── Data pipeline ─────────────────────────────────────────────────────────────
train_ds = keras.utils.image_dataset_from_directory(
    os.path.join(args.data_dir, "train"),
    image_size=IMG_SIZE,
    batch_size=BATCH,
    label_mode="binary",
    shuffle=True,
    seed=42,
)

val_ds = keras.utils.image_dataset_from_directory(
    os.path.join(args.data_dir, "val"),
    image_size=IMG_SIZE,
    batch_size=BATCH,
    label_mode="binary",
    shuffle=False,
)

# Normalise + prefetch
normalization = layers.Rescaling(1./255)

def preprocess(img, label):
    return normalization(img), label

train_ds = train_ds.map(preprocess, AUTOTUNE).prefetch(AUTOTUNE)
val_ds   = val_ds.map(preprocess, AUTOTUNE).prefetch(AUTOTUNE)

# ── Augmentation ──────────────────────────────────────────────────────────────
augment = keras.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.15),
    layers.RandomZoom(0.1),
    layers.RandomContrast(0.1),
], name="augmentation")

# ── Model: Transfer Learning from MobileNetV2 ─────────────────────────────────
base_model = keras.applications.MobileNetV2(
    input_shape=(*IMG_SIZE, 3),
    include_top=False,
    weights="imagenet",
)
base_model.trainable = False   # Phase 1: freeze base

inputs  = keras.Input(shape=(*IMG_SIZE, 3))
x       = augment(inputs)
x       = base_model(x, training=False)
x       = layers.GlobalAveragePooling2D()(x)
x       = layers.BatchNormalization()(x)
x       = layers.Dropout(0.3)(x)
x       = layers.Dense(128, activation="relu")(x)
x       = layers.Dropout(0.2)(x)
outputs = layers.Dense(1, activation="sigmoid", name="output")(x)

model = keras.Model(inputs, outputs, name="oncolens_cnn")
model.summary()

# ── Phase 1: Train head only ──────────────────────────────────────────────────
model.compile(
    optimizer=keras.optimizers.Adam(args.lr),
    loss="binary_crossentropy",
    metrics=["accuracy"],
)

callbacks = [
    keras.callbacks.EarlyStopping(patience=5, restore_best_weights=True, monitor="val_loss"),
    keras.callbacks.ReduceLROnPlateau(factor=0.5, patience=3, monitor="val_loss"),
    keras.callbacks.ModelCheckpoint(args.output, save_best_only=True, monitor="val_loss"),
]

print("\n── Phase 1: Training classification head ──")
history1 = model.fit(
    train_ds, validation_data=val_ds,
    epochs=args.epochs, callbacks=callbacks,
)

# ── Phase 2: Fine-tune top layers of base ────────────────────────────────────
print("\n── Phase 2: Fine-tuning base model ──")
base_model.trainable = True

# Freeze all except the last 30 layers
for layer in base_model.layers[:-30]:
    layer.trainable = False

model.compile(
    optimizer=keras.optimizers.Adam(args.lr / 10),
    loss="binary_crossentropy",
    metrics=["accuracy"],
)

history2 = model.fit(
    train_ds, validation_data=val_ds,
    epochs=args.finetune, callbacks=callbacks,
)

# ── Save final model ──────────────────────────────────────────────────────────
model.save(args.output)
print(f"\n✅ Model saved to {args.output}")

# ── Plot training history ─────────────────────────────────────────────────────
def combine(h1, h2, key):
    return h1.history.get(key, []) + h2.history.get(key, [])

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
ft_start  = len(history1.history["accuracy"])

for ax, metric, title in zip(
    axes,
    [("accuracy", "val_accuracy"), ("loss", "val_loss")],
    ["Accuracy", "Loss"],
):
    train_vals = combine(history1, history2, metric[0])
    val_vals   = combine(history1, history2, metric[1])
    epochs_range = range(len(train_vals))

    ax.plot(epochs_range, train_vals, label=f"Train {title.split()[0]}")
    ax.plot(epochs_range, val_vals,   label=f"Val {title.split()[0]}")
    ax.axvline(ft_start, color="gray", linestyle="--", label="Fine-tune start")
    ax.set_title(title); ax.legend()

plt.tight_layout()
plt.savefig("training_history.png", dpi=150)
print("📊 Training history saved to training_history.png")
