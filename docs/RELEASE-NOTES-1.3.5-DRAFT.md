# Saguaro 1.3.5 - draft release notes

A plain-words draft of the 1.3.5 release notes for users. Source: the CHANGELOG's 1.3.5 section
(branch `saguaro/q1-int-135b`). The 12-07 work-queue entries the plan also names live outside this
worktree and were not readable here; the task's REPORT says so. Items that are not merged yet are
marked **pending**. Every figure below is one the CHANGELOG carries; none is invented.

## What you get

**Windows: Qwen4-35B-A3B, Qwen3.8-Flash-Next and Hy4-Flash can be set up (source build).**
`START-SAGUARO.bat` builds their engines with MSVC (NVIDIA) or AMD's HIP SDK. The setup says they are
written for Windows and not yet built or run on a Windows PC until the first runs pass. Qwen4's
conversation memory grows with the conversation on Windows too, and reads Windows' memory pressure.
Ling-3.2-air can be set up on AMD PCs too (source build). And `--update` now replaces a running engine
on Windows: it moves the old one aside and builds the new one at the config's path, so an update no
longer has to stop the server first.

**Qwen4-35B-A3B: the MTP draft layer Unsloth updated on Dec 7.** Unsloth re-uploaded the GGUFs with the
updated MTP block built into every quant's shard 1 (the same sizes, new bytes in the MTP block only).
New setups download it; `--update` grafts it into existing installs - only the changed bytes (0.5-1.7 GB
of a 10-40 GB shard) are downloaded, the file on disk is checked to be the previous release and the
patched one to be the current release (sha256, both), and the block is patched in place and read back.
Saved conversations survive the graft. The one quant whose MTP is a separate file (Q8_0) has that file
re-downloaded whole, and the update says its saved conversations are dropped. On a Mortar (RX 9070 XT,
same engine, only `--mtp` changed, interleaved): median decode 105.0 -> 113.0 / 109.6 tokens/s.

**Mac: the models page no longer calls a Mac's GLM config "missing", and a Mac's card says Metal.** A
Mac's GLM config runs `--gguf` (no pack), so the missing-check took the pack path and refused a complete
config; it now checks the exe and its `--gguf` file like the other cases. The about line named every
non-HIP backend CUDA; a Mac's card now says Metal.

**Docs: docs/WINDOWS.md is now the whole Windows install story**, and the README's Quick start names it.
It states the 1.3.5 Windows tier up front, names the AMD path beside the CUDA one, and adds Updating and
Known limits sections.

**Also in this release, all off by default:** a batch slot left alone decodes at solo speed in place
(`SAGUARO_SOLO_IN_PLACE`); the resident K/V can borrow from the elastic pool and grow into free VRAM
(`SAGUARO_KV_ELASTIC_VRAM`, `SAGUARO_KV_RESIDENT_ELASTIC`); the suffix drafter re-locks onto unchanged
text past an edit (`SAGUARO_BURST_EDIT`). The Monitor's Speculation tile shows the drafts' running
totals.

**Pending (not yet merged):**

- Qwen4's draft floor `--spec-min-p` moves 0.7 -> 0.5.
- Stall fixes: the PLE table's read gets an auto mode that keeps it in RAM when it fits, and a detector
  names what holds the batch loop when a stall happens.
- Fewer NVMe writes: a switch reuses a checkpoint state the save file already holds instead of writing
  it again each turn, and write-behind switches (a delay, a minimum length, a daily budget) pace the
  conversation saves.

## What to do on update

- Linux / Mac: the page's Settings › About and updates (the About > Update button), or `git pull` then
  `./setup.sh`. It recompiles only what changed and starts; the model is not downloaded again.
- Windows: `START-SAGUARO.bat` (or the About > Update button). `START-SAGUARO.bat --update` moves the
  checkout and rebuilds every installed config's engines; it never starts a server.
- Qwen4 installs get the Dec 7 MTP layer automatically on `--update` (only the changed bytes are
  downloaded). Saved conversations survive, except Q8_0's (see Known limits).

## Known limits

- The Windows source builds (Qwen4, Qwen3.8-Flash-Next, Hy4-Flash, Ling) are written for Windows and not
  yet built or run on a Windows PC until the first runs pass.
- Saguaro is not a service on Windows: nothing in the repo installs one, and the server and engine end
  with the terminal.
- Stop Saguaro before updating by hand on Windows - it keeps a running program's files locked (`--update`
  moves a running engine aside for you).
- Q8_0's MTP is a separate file: the graft re-downloads it whole and the update drops its saved
  conversations.