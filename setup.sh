#!/usr/bin/env bash
set -euo pipefail

mkdir -p models vendor bin

echo "[1/2] Downloading SmolLM-135M Q8_0 GGUF..."
wget -c -O models/smollm-135m-instruct-add-basics-q8_0.gguf \
  https://huggingface.co/HuggingFaceTB/smollm-135M-instruct-v0.2-Q8_0-GGUF/resolve/main/smollm-135m-instruct-add-basics-q8_0.gguf

if [ ! -f bin/llama-server ]; then
    echo "[2/2] Cloning and building llama.cpp..."
    git clone --depth 1 https://github.com/ggml-org/llama.cpp.git vendor/llama.cpp
    cmake -S vendor/llama.cpp -B vendor/llama.cpp/build -DLLAMA_CURL=OFF
    cmake --build vendor/llama.cpp/build --config Release -j"$(nproc)" --target llama-server llama-cli
    cp vendor/llama.cpp/build/bin/llama-server vendor/llama.cpp/build/bin/llama-cli bin/
fi

echo "Setup complete. Run: ./bin/llama-server -m models/smollm-135m-instruct-add-basics-q8_0.gguf"
