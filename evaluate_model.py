import sys, os, glob, time
from ultralytics import YOLO

SAFE_SPECIES = {"rosella", "king_parrot", "lorikeet", "rainbow_lorikeet", "kookaburra", "magpie", "miner"}
TARGET_SPECIES = {"cockatoo", "galah", "pigeon"}
SAFE_RUNNER_THRESHOLD = 0.15
TARGET_CONF_THRESHOLD = 0.75

model_path = sys.argv[1] if len(sys.argv) > 1 else "runs/classify/bird_classifier_v3/weights/best.pt"
if not os.path.exists(model_path):
    print(f"ERROR: Model not found at {model_path}")
    sys.exit(1)

print(f"\n=== BENCHMARKING: {model_path} ===")
model = YOLO(model_path)

safe_total = safe_protected = safe_false_sprays = 0
target_total = target_caught = target_missed = 0
misses = []
times_ms = []

for true_sp in sorted(os.listdir("benchmark_set")):
    sp_dir = os.path.join("benchmark_set", true_sp)
    if not os.path.isdir(sp_dir):
        continue
    for img_p in sorted(glob.glob(os.path.join(sp_dir, "*.jpg"))):
        t0 = time.time()
        res = model(img_p, imgsz=224, verbose=False)[0]
        times_ms.append((time.time() - t0) * 1000)

        top1 = res.names[res.probs.top1].lower()
        top1_c = float(res.probs.top1conf)
        top2 = res.names[res.probs.top5[1]].lower()
        top2_c = float(res.probs.data[res.probs.top5[1]])

        # Exact live_monitor.py Safe-Bird Shield logic
        if top1 in SAFE_SPECIES:
            action = "SAFE_VETO"
        elif top2 in SAFE_SPECIES and top2_c >= SAFE_RUNNER_THRESHOLD and top1 not in TARGET_SPECIES:
            action = "SAFE_VETO"
        elif top1 in TARGET_SPECIES and top1_c >= TARGET_CONF_THRESHOLD:
            action = "SPRAY"
        else:
            action = "IGNORE"

        if true_sp in SAFE_SPECIES:
            safe_total += 1
            if action == "SPRAY":
                safe_false_sprays += 1
                misses.append(f"  [FALSE SPRAY] True: {true_sp:<12} | Pred: {top1} ({top1_c*100:.1f}%), 2nd: {top2} ({top2_c*100:.1f}%) | {os.path.basename(img_p)}")
            else:
                safe_protected += 1
        elif true_sp in TARGET_SPECIES:
            target_total += 1
            if action == "SPRAY":
                target_caught += 1
            else:
                target_missed += 1
                misses.append(f"  [MISSED PEST] True: {true_sp:<12} | Pred: {top1} ({top1_c*100:.1f}%), 2nd: {top2} ({top2_c*100:.1f}%) | {os.path.basename(img_p)}")

avg_ms = sum(times_ms) / len(times_ms) if times_ms else 0
safe_rate = (safe_protected / safe_total * 100) if safe_total else 0
target_rate = (target_caught / target_total * 100) if target_total else 0

print(f"\nNative Bird Protection : {safe_protected}/{safe_total} ({safe_rate:.1f}%) — False Sprays: {safe_false_sprays}")
print(f"Target Pest Deterrence : {target_caught}/{target_total} ({target_rate:.1f}%) — Missed Pests: {target_missed}")
print(f"Avg Inference Speed    : {avg_ms:.1f} ms/crop")

if misses:
    print("\n--- Errors to Inspect ---")
    for m in misses:
        print(m)

print("\n=== DEPLOYMENT VERDICT ===")
if safe_false_sprays == 0 and target_rate >= 85.0:
    print("✅ PASS: Safe to deploy to production.")
else:
    print("❌ DO NOT DEPLOY: Fix false sprays or missed pests first.")
