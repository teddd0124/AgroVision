import os
import json
import torch
import torch.nn as nn
from torchvision import datasets, transforms, models

# ===================================================
# ⚠️ CHANGE THIS PATH TO YOUR EXTRACTED DATASET FOLDER
DATA_DIR = r"C:\Users\teddd\Documents\exp\PlantVillage"
# ===================================================

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"🖥️ Using device: {device}")

transform = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
])

print("📂 Loading dataset...")
dataset = datasets.ImageFolder(DATA_DIR, transform=transform)
dataloader = torch.utils.data.DataLoader(dataset, batch_size=32, shuffle=True, num_workers=0)

class_names = dataset.classes
num_classes = len(class_names)
print(f"✅ Found {num_classes} classes")

print("🏗️ Building MobileNetV2 model...")
model = models.mobilenet_v2(weights=models.MobileNet_V2_Weights.IMAGENET1K_V1)
model.classifier[1] = nn.Linear(model.last_channel, num_classes)

for param in model.features.parameters():
    param.requires_grad = False

model = model.to(device)
criterion = nn.CrossEntropyLoss()
optimizer = torch.optim.Adam(model.classifier.parameters(), lr=0.001)

print("🚀 Training for 10 epochs...")
model.train()
for epoch in range(10):
    running_loss = 0.0
    correct = 0
    total = 0
    for images, labels in dataloader:
        images, labels = images.to(device), labels.to(device)
        optimizer.zero_grad()
        outputs = model(images)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()
        running_loss += loss.item()
        _, predicted = torch.max(outputs, 1)
        total += labels.size(0)
        correct += (predicted == labels).sum().item()
    acc = 100 * correct / total
    print(f"  Epoch {epoch+1}/10 - Loss: {running_loss/len(dataloader):.4f} - Acc: {acc:.2f}%")

torch.save(model.state_dict(), "crop_disease_model.pth")
print("💾 Saved: crop_disease_model.pth")

with open("class_names.txt", "w") as f:
    f.write("\n".join(class_names))
print("📝 Saved: class_names.txt")

mapping = {}
for name in class_names:
    lower = name.lower()
    if "healthy" in lower:
        mapping[name] = "OPTIMAL"
    elif any(x in lower for x in [
        "scab", "blight", "rot", "mold", "virus",
        "mildew", "rust", "spot", "canker", "mosaic"
    ]):
        mapping[name] = "PATHOLOGICAL"
    else:
        mapping[name] = "STRESSED"

with open("disease_mapping.json", "w") as f:
    json.dump(mapping, f, indent=2)
print("🗺️ Saved: disease_mapping.json")
print("\n✅ ALL DONE! You now have 3 model files.")