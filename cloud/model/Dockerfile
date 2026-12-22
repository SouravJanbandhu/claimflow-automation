FROM docker.io/curlimages/curl:8.16.0 AS download
WORKDIR /tmp
RUN curl -fsSL --retry 3 'https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/41ba88dbac95fed2528c92514c131d73eb5a174b/Qwen2.5-0.5B-Instruct-Q4_0.gguf' -o model.gguf && \
    echo "c8cd5f37dd1235fb010c45316d4ff8af875e1a4e0ff368b4bf6cacb9053d4919  model.gguf" | sha256sum -c -
FROM ghcr.io/ggml-org/llama.cpp:server@sha256:c20a5c1a2aa5ece0e556270fd424ca95fe4323ee63e7f971670a8db3032cde77
COPY --from=download /tmp/model.gguf /app/claim.gguf
USER 1000
CMD ["-m","/app/claim.gguf","--host","::","--port","8080","-c","1024","-b","64","-ub","32","-t","1","-np","1","--no-webui","--no-warmup"]
