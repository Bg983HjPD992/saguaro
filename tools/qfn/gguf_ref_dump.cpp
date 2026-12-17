// tools/qfn/gguf_ref_dump.cpp - teacher-forced logits from a llama.cpp GGUF, for the BF16 KL reference on the
// CPU (PLAN-bf16-ref-llamacpp): the BF16 model's own next-token distributions on tools/qfn/kl-set-qwen4.json's
// prompts, stored by tools/qfn/gguf_ref.py as a kl.py reference directory (the same logpos.tsv / first.<k> /
// meta.json shapes tools/qfn/bf16_ref.py writes through transformers - which never finished one 9.5K-token prompt
// in an hour on mangonel's CPU, ref/probe.log: causal_conv1d and chunk_gated_delta_rule fall back to pure PyTorch
// there).  llama.cpp runs this architecture (qwen4exp) with its own CPU kernels - ggml_gated_delta_net_ext and
// the QSA indexer - so the same reference is a batched prefill of each prompt's head plus one decode per scored
// tail position, reading llama_get_logits_ith after every one.
//
//   gguf_ref_dump <model.gguf> <ids.txt> <out.bin> [threads]
//
// ids.txt: one prompt per line, "<tail> <id> <id> ... <id>" - the whole prompt's token ids, the first number the
// number of TAIL positions whose logits to write (the prompt's last `tail` positions, n-tail .. n-1; the head is
// prefilled for its KV only).  out.bin: the rows, float32, n_vocab wide, prompt order, `tail` rows per prompt.
// stdout is machine-readable JSON lines (one {"i","n","tail","prefill_s","tail_s"} per prompt, then
// {"done","vocab","prompts","rows","bytes"}); human logs go to stderr.  Any decode failure, an out-of-range token
// id, or a short write exits non-zero with the reason - the caller checks the row count against its plan and must
// never key tail rows with head positions.
//
// CPU only by construction (n_gpu_layers = 0).  Built out-of-tree against a llama.cpp build (the same command
// tools/llm_logits_dump.cpp's header gives); the reference run wants -DGGML_CUDA=OFF.
#include "llama.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

// the prefill chunk size = the context's n_batch/n_ubatch (main sets both to this)
static constexpr int32_t PREFILL_CHUNK = 512;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// One prompt: prefill ids[0 .. n-tail-1] in PREFILL_CHUNK chunks (no logits), then decode the last `tail` tokens
// one at a time, writing each position's full-vocab logits row.  The KV (and the model's recurrent state) is
// cleared before the call, so positions restart at 0 and no state carries between prompts.
static int dump_prompt(llama_context * ctx, const llama_vocab * vocab,
                       const std::vector<llama_token> & ids, int32_t tail, FILE * out, int prompt_i) {
    const int32_t n = (int32_t) ids.size();
    const int32_t n_vocab = llama_vocab_n_tokens(vocab);
    llama_batch_ext * batch = llama_batch_ext_init(ctx);
    if (!batch) {
        std::fprintf(stderr, "gguf_ref_dump: prompt %d: batch init failed\n", prompt_i);
        return 1;
    }
    // prefill: chunks of PREFILL_CHUNK tokens (the context's n_batch/n_ubatch), positions explicit, no output
    // logits (the head is KV only)
    double t_prefill = 0.0;
    {
        const double tp = now_s();
        const int32_t head = n - tail;
        const int32_t chunk = std::min<int32_t>(head, PREFILL_CHUNK);
        for (int32_t at = 0; at < head; ) {
            const int32_t len = std::min<int32_t>(chunk, head - at);
            llama_batch_ext_clear(batch);
            for (int32_t i = 0; i < len; ++i) {
                const int32_t idx = llama_batch_ext_add_token(batch, 0, ids[at + i]);
                if (idx < 0) {
                    std::fprintf(stderr, "gguf_ref_dump: prompt %d: cannot add token %d (pos %d): %d\n",
                                 prompt_i, (int) ids[at + i], at + i, idx);
                    llama_batch_ext_free(batch);
                    return 1;
                }
                const llama_pos pos = at + i;
                llama_batch_ext_set_pos(batch, idx, &pos);
            }
            const int32_t rc = llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch);
            if (rc != 0) {
                std::fprintf(stderr, "gguf_ref_dump: prompt %d: prefill failed at %d (rc %d)\n", prompt_i, at, rc);
                llama_batch_ext_free(batch);
                return 1;
            }
            at += len;
        }
        t_prefill = now_s() - tp;
    }
    // the tail: one token per decode, logits after every position
    const double tt = now_s();
    for (int32_t t = 0; t < tail; ++t) {
        const int32_t pos = n - tail + t;
        llama_batch_ext_clear(batch);
        const int32_t idx = llama_batch_ext_add_token(batch, 0, ids[pos]);
        if (idx < 0) {
            std::fprintf(stderr, "gguf_ref_dump: prompt %d: cannot add token %d (pos %d): %d\n",
                         prompt_i, (int) ids[pos], pos, idx);
            llama_batch_ext_free(batch);
            return 1;
        }
        llama_batch_ext_set_pos(batch, idx, &pos);
        llama_batch_ext_set_output_logits(batch, idx, true);
        const int32_t rc = llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch);
        if (rc != 0) {
            std::fprintf(stderr, "gguf_ref_dump: prompt %d: tail decode failed at %d (rc %d)\n", prompt_i, pos, rc);
            llama_batch_ext_free(batch);
            return 1;
        }
        const float * lg = llama_get_logits_ith(ctx, 0);
        if (!lg) {
            std::fprintf(stderr, "gguf_ref_dump: prompt %d: no logits at %d\n", prompt_i, pos);
            llama_batch_ext_free(batch);
            return 1;
        }
        if (std::fwrite(lg, sizeof(float), (size_t) n_vocab, out) != (size_t) n_vocab) {
            std::fprintf(stderr, "gguf_ref_dump: prompt %d: short write at %d\n", prompt_i, pos);
            llama_batch_ext_free(batch);
            return 1;
        }
    }
    llama_batch_ext_free(batch);
    const double t_tail = now_s() - tt;
    std::printf("{\"i\":%d,\"n\":%d,\"tail\":%d,\"prefill_s\":%.1f,\"tail_s\":%.1f,\"tail_tok_s\":%.2f}\n",
                prompt_i, n, tail, t_prefill, t_tail, t_tail > 0 ? tail / t_tail : 0.0);
    std::fflush(stdout);
    std::fprintf(stderr, "gguf_ref_dump: prompt %d: %d tokens, tail %d, prefill %.1f s, tail %.1f s\n",
                 prompt_i, n, tail, t_prefill, t_tail);
    return 0;
}

int main(int argc, char ** argv) {
    if (argc < 4 || argc > 5) {
        std::fprintf(stderr, "usage: %s <model.gguf> <ids.txt> <out.bin> [threads]\n", argv[0]);
        return 2;
    }
    const int threads = argc == 5 ? std::atoi(argv[4]) : 0;

    // the manifest: one prompt per line, "<tail> <id> ..."; read it all first (n_ctx depends on the longest).
    // getline (not a fixed buffer) so a long prompt line - the real set's longest is ~29K ids - is never truncated.
    std::vector<std::vector<llama_token>> prompts;
    std::vector<int32_t> tails;
    {
        std::ifstream mf(argv[2]);
        if (!mf) {
            std::fprintf(stderr, "gguf_ref_dump: cannot read %s\n", argv[2]);
            return 1;
        }
        std::string line;
        int lineno = 0;
        while (std::getline(mf, line)) {
            ++lineno;
            std::istringstream ss(line);
            std::vector<llama_token> ids;
            std::string tok;
            long long tail = -1;
            while (ss >> tok) {   // every whitespace-separated token must be a non-negative integer
                bool numeric = !tok.empty();
                for (char ch : tok)
                    if (!std::isdigit(static_cast<unsigned char>(ch))) { numeric = false; break; }
                if (!numeric) {
                    std::fprintf(stderr, "gguf_ref_dump: %s line %d: non-integer token '%s'\n",
                                 argv[2], lineno, tok.c_str());
                    return 1;
                }
                const long long v = std::strtoll(tok.c_str(), nullptr, 10);
                if (tail < 0) tail = v;
                else ids.push_back((llama_token) v);
            }
            if (tail < 0) continue;   // a blank line
            if (ids.empty() || tail < 1 || tail > (long long) ids.size()) {
                std::fprintf(stderr, "gguf_ref_dump: %s line %d: tail %lld with %zu ids (want 1 <= tail <= n)\n",
                             argv[2], lineno, tail, ids.size());
                return 1;
            }
            prompts.push_back(std::move(ids));
            tails.push_back((int32_t) tail);
        }
    }
    if (prompts.empty()) {
        std::fprintf(stderr, "gguf_ref_dump: %s holds no prompts\n", argv[2]);
        return 1;
    }

    llama_model_params mp = llama_model_default_params();
    mp.n_gpu_layers = 0;                       // CPU only: this tool IS the CPU reference
    llama_model * model = llama_model_load_from_file(argv[1], mp);
    if (!model) {
        std::fprintf(stderr, "gguf_ref_dump: model load failed: %s\n", argv[1]);
        return 1;
    }
    const llama_vocab * vocab = llama_model_get_vocab(model);
    const int32_t n_vocab = llama_vocab_n_tokens(vocab);

    uint32_t n_ctx_max = 0;
    for (const auto & ids : prompts) n_ctx_max = std::max<uint32_t>(n_ctx_max, (uint32_t) ids.size());
    llama_context_params cp = llama_context_default_params();
    cp.n_ctx       = n_ctx_max + 8;
    cp.n_batch     = PREFILL_CHUNK;            // the prefill chunks
    cp.n_ubatch    = PREFILL_CHUNK;
    cp.n_seq_max   = 1;
    cp.n_threads   = threads > 0 ? threads : (int32_t) std::thread::hardware_concurrency();
    cp.n_threads_batch = cp.n_threads;
    cp.no_perf     = true;
    llama_context * ctx = llama_init_from_model(model, cp);
    if (!ctx) {
        std::fprintf(stderr, "gguf_ref_dump: context init failed (n_ctx %u)\n", cp.n_ctx);
        llama_model_free(model);
        return 1;
    }
    std::fprintf(stderr, "gguf_ref_dump: %s: vocab %d, %zu prompts (longest %u), n_ctx %u, %d threads\n",
                 argv[1], n_vocab, prompts.size(), n_ctx_max, cp.n_ctx, cp.n_threads);

    std::FILE * out = std::fopen(argv[3], "wb");
    if (!out) {
        std::fprintf(stderr, "gguf_ref_dump: cannot write %s\n", argv[3]);
        llama_free(ctx);
        llama_model_free(model);
        return 1;
    }

    llama_memory_t mem = llama_get_memory(ctx);
    int64_t rows = 0;
    for (size_t i = 0; i < prompts.size(); ++i) {
        // token ids must be in range: a set built for another vocab is a wrong reference, not a crash
        for (llama_token id : prompts[i]) {
            if (id < 0 || id >= n_vocab) {
                std::fprintf(stderr, "gguf_ref_dump: prompt %zu: token %d out of range (vocab %d)\n", i, (int) id,
                             n_vocab);
                std::fclose(out);
                llama_free(ctx);
                llama_model_free(model);
                return 1;
            }
        }
        llama_memory_clear(mem, true);         // KV and the recurrent state: every prompt starts clean
        if (dump_prompt(ctx, vocab, prompts[i], tails[i], out, (int) i) != 0) {
            std::fclose(out);
            llama_free(ctx);
            llama_model_free(model);
            return 1;
        }
        rows += tails[i];
    }
    std::fclose(out);
    const int64_t bytes = rows * (int64_t) n_vocab * (int64_t) sizeof(float);
    std::printf("{\"done\":true,\"vocab\":%d,\"prompts\":%zu,\"rows\":%lld,\"bytes\":%lld}\n",
                n_vocab, prompts.size(), (long long) rows, (long long) bytes);
    std::fflush(stdout);
    llama_free(ctx);
    llama_model_free(model);
    return 0;
}