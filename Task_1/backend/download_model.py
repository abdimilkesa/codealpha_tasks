
from huggingface_hub import snapshot_download

model_path = snapshot_download(
    repo_id="cis-lmu/glotlid",
    local_dir="models/glotlid"
)

print("GlotLID model downloaded successfully!")
print("Model location:", model_path)
