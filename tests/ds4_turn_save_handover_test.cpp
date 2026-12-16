// tests/ds4_turn_save_handover_test.cpp - PLAN-ds4-turn-save-handover: DS4's turn save is the delayed slot write
// (include/maya/program/bg_writer.hpp's BgWriter, delay_s = turn_save_delay_s() - SAGUARO_TURN_SAVE_DELAY_S, 120 s
// by default, the parse pinned in tests/bg_writer_test.cpp's scenario 13; the engine wires it at
// src/ds4/ds4_main.cpp:1734) and its handover is the slot hand-back (ds4_main.cpp's slot_take:1475 - a writing
// slot is taken back from its RAM copy, ds4_slots.hpp:10-13, and its key is claimed at the end, :1529-1534: a
// queued write is dropped, a running one stops at its next block).  QFN's reference is the turn-save delay
// (1.3.6: engines/qfn/src/core/session_dir.cpp's write_turn queues with due = now + turn_save_delay, :612, and
// the writer waits the delay out, :489-495) and the turn-save handover (1.3.7-rc9: SessionDir::land_turn,
// session_dir.cpp:903-927, and generate.cpp's TurnHold - a conversation that leaves its place unparked lands its
// queued save instead of dropping it).  DS4 needs no land_turn: a writing slot keeps its RAM copy until its write
// lands (the room plan never evicts it, ds4_main.cpp:1214), so a take-back inside the delay is served from RAM
// and the queued write is dropped - the save dir never sees the file.
//
// Against a real BgWriter and a real (fake-save-dir) folder, as tests/ds4_slots_test.cpp: the delayed write waits
// out the delay on the writer thread and lands complete; a take during the delay claims the queued write - the
// folder never sees the file, not even its .tmp - and the RAM copy serves; a take during a running write stops it
// at its next block and removes its .tmp; a claim that arrives after the write landed keeps the file (claim true:
// only a PENDING save is dropped).  Pure C++, no CUDA, no model: fake write fns and sub-second delays, total
// under 2 s.
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "maya/program/bg_writer.hpp"

#include "../src/ds4/ds4_slots.hpp"

#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <memory>
#include <random>
#include <string>
#include <thread>
#include <vector>

using maya::ds4::SlotRec;
using maya::ds4::SlotState;
using maya::ds4::SlotTable;
using maya::program::BgWriter;
using State = BgWriter::State;
namespace fs = std::filesystem;

namespace {

// Poll `f` once a millisecond until it is true or `limit` seconds pass: the writer thread's beats, never a fixed
// sleep that would flake on a loaded machine (as tests/ds4_slots_test.cpp's).
template <class F>
bool within(double limit_s, F f) {
    const auto t0 = std::chrono::steady_clock::now();
    while (!f()) {
        if (std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() > limit_s) return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    return true;
}

std::shared_ptr<std::vector<uint8_t>> bytes_of(const char* s) {
    return std::make_shared<std::vector<uint8_t>>(s, s + std::strlen(s));
}

// One kept conversation's row: the table's bookkeeping never looks at the bytes' content, only their size
SlotRec make_slot(uint64_t used, const char* data) {
    SlotRec s;
    s.tokens = {1, 2, 3};
    s.used = used;
    s.data = bytes_of(data);
    s.cks = {2};
    return s;
}

// A write fn like the engine's slot_write_job (ds4_main.cpp:1249): the .tmp appears first, the bytes go in blocks,
// a cancelled write removes its .tmp, and the file is renamed into place only when it is complete.  `started` is
// set when the write begins and `pause_ms` holds each block, so a take's claim can land mid-write.
std::function<bool(const std::atomic<bool>&)> file_writer(std::string path,
                                                          std::shared_ptr<std::vector<uint8_t>> data,
                                                          std::shared_ptr<std::atomic<bool>> started,
                                                          int pause_ms) {
    return [path, data, started, pause_ms](const std::atomic<bool>& cancel) -> bool {
        std::ofstream f(path + ".tmp", std::ios::binary | std::ios::trunc);
        started->store(true);
        size_t off = 0;
        const size_t block = 2;
        while (off < data->size()) {
            std::this_thread::sleep_for(std::chrono::milliseconds(pause_ms));
            if (cancel.load(std::memory_order_relaxed)) {
                f.close();
                std::filesystem::remove(path + ".tmp");
                return false;
            }
            const size_t k = std::min(block, data->size() - off);
            f.write((const char*) data->data() + off, (std::streamsize) k);
            off += k;
        }
        f.flush();
        if (!f) {
            std::filesystem::remove(path + ".tmp");
            return false;
        }
        std::error_code ec;
        fs::rename(path + ".tmp", path, ec);
        return !ec;
    };
}

// The folder's contents: every entry's file name, sorted
std::vector<std::string> dir_list(const fs::path& dir) {
    std::vector<std::string> v;
    for (const auto& e : fs::directory_iterator(dir)) v.push_back(e.path().filename().string());
    std::sort(v.begin(), v.end());
    return v;
}

}  // namespace

int main() {
    std::random_device rd;
    const fs::path dir =
        fs::temp_directory_path() / ("ds4_turn_save_handover_test-" + std::to_string(rd()) + "-" +
                                     std::to_string((long) std::chrono::steady_clock::now().time_since_epoch().count()));
    fs::create_directories(dir);
    struct Cleanup {
        fs::path p;
        ~Cleanup() { std::error_code ec; fs::remove_all(p, ec); }
    } cleanup{dir};

    // 1. the write-behind delay: the slot's folder write waits out the delay on the writer thread - the folder
    //    sees nothing while the job is queued - and lands complete when it is due (the delayed turn save; QFN's
    //    due rule session_dir.cpp:612 + the writer's wait, :489-495)
    {
        const fs::path sdir = dir / "s1";
        fs::create_directories(sdir);
        SlotTable t;
        const size_t i = t.add(make_slot(1, "delayed"));
        BgWriter::Options o;
        o.delay_s = 0.3;
        BgWriter w(std::move(o));
        const std::string path = (sdir / "delayed.bin").string();
        const auto data = t.slots()[i].data;
        const auto started = std::make_shared<std::atomic<bool>>(false);
        std::atomic<bool> wrote_off_thread{false};
        const auto id = std::this_thread::get_id();
        auto wf = file_writer(path, data, started, 0);
        BgWriter::Job j;
        j.key = 101;
        j.bytes = data->size();
        j.write = [wf, &wrote_off_thread, id](const std::atomic<bool>& cancel) -> bool {
            wrote_off_thread.store(std::this_thread::get_id() != id);
            return wf(cancel);
        };
        assert(w.submit(j));
        t.mark_writing(i, 101, path);
        assert(w.state(101) == State::queued);
        assert(!fs::exists(path) && !fs::exists(path + ".tmp"));   // (queued: the folder sees nothing)
        assert(within(5.0, [&] { return w.state(101) == State::yes; }));
        assert(wrote_off_thread.load());   // (the write ran on the writer thread, never the caller's)
        std::vector<BgWriter::Result> res;
        w.drain_done(res);
        assert(res.size() == 1 && res[0].key == 101 && res[0].ok);
        const size_t k = t.find_writing(res[0].key);
        assert(k == i);
        t.to_disk(k, path);   // (the engine's slot_commit: the RAM copy goes with it)
        assert(t.slots()[i].state == SlotState::disk && t.slots()[i].data == nullptr);
        std::ifstream f(path, std::ios::binary);
        const std::string s((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        assert(s == "delayed");
        assert(dir_list(sdir).size() == 1);   // (the .tmp is gone: only the complete file)
    }

    // 2. the handover during the delay (the plan's handover, queued case): the take-back arrives before the job is
    //    due, claims it - the queued write is dropped (bg_writer.hpp:198-221), the folder NEVER sees the file, not
    //    even its .tmp - and the RAM copy serves: the slot is RAM again with its bytes intact (slot_take's
    //    to_ram, ds4_main.cpp:1533; the RAM copy is what slot_load reads, :1499)
    {
        const fs::path sdir = dir / "s2";
        fs::create_directories(sdir);
        SlotTable t;
        const size_t i = t.add(make_slot(1, "handover"));
        BgWriter::Options o;
        o.delay_s = 0.3;
        BgWriter w(std::move(o));
        const std::string path = (sdir / "handover.bin").string();
        const auto data = t.slots()[i].data;
        const auto started = std::make_shared<std::atomic<bool>>(false);
        BgWriter::Job j;
        j.key = 102;
        j.bytes = data->size();
        j.write = file_writer(path, data, started, 0);
        assert(w.submit(j));
        t.mark_writing(i, 102, path);
        assert(w.state(102) == State::queued);
        assert(!w.claim(102));   // (the take: a queued write is dropped, the file is not complete)
        assert(w.state(102) == State::no);
        t.to_ram(i);
        assert(t.slots()[i].state == SlotState::ram);
        assert(t.slots()[i].data == data && t.slots()[i].data->size() == 8);   // (the in-memory state serves)
        assert(t.lru_ram() == i);   // (it is RAM again: the cap loop may pick it)
        std::this_thread::sleep_for(std::chrono::milliseconds(500));   // (well past the 0.3 s due)
        assert(!fs::exists(path) && !fs::exists(path + ".tmp"));   // (the dropped write never ran)
        assert(dir_list(sdir).empty());
        std::vector<BgWriter::Result> res;
        w.drain_done(res);
        assert(res.empty());   // (a dropped write reports nothing: no done, no Result)
    }

    // 3. the handover during a running write: the take's claim lands mid-write - the write stops at its next block
    //    and removes its .tmp (slot_write_job's cancel poll, ds4_main.cpp:1268-1272), the folder never sees the
    //    file, and the RAM copy serves (claim waits the stop out, bg_writer.hpp:209-212 - a bounded wait, past the
    //    state's load: slot_take loads from the RAM copy first, :1499, and claims last, :1529)
    {
        const fs::path sdir = dir / "s3";
        fs::create_directories(sdir);
        SlotTable t;
        const size_t i = t.add(make_slot(1, "running handover x"));   // (18 bytes: 9 blocks of 2, 10 ms apart)
        BgWriter::Options o;
        o.delay_s = 0;
        BgWriter w(std::move(o));
        const std::string path = (sdir / "running.bin").string();
        const auto data = t.slots()[i].data;
        const auto started = std::make_shared<std::atomic<bool>>(false);
        BgWriter::Job j;
        j.key = 103;
        j.bytes = data->size();
        j.write = file_writer(path, data, started, 10);
        assert(w.submit(j));
        t.mark_writing(i, 103, path);
        assert(within(5.0, [&] { return started->load(); }));
        std::this_thread::sleep_for(std::chrono::milliseconds(15));   // (mid-write: block 1 or 2 of 9)
        assert(w.state(103) == State::writing);
        assert(!w.claim(103));   // (the take: the running write stops at its next block)
        assert(w.state(103) == State::no);
        t.to_ram(i);
        assert(t.slots()[i].state == SlotState::ram);
        assert(t.slots()[i].data == data && t.slots()[i].data->size() == 18);
        assert(!fs::exists(path) && !fs::exists(path + ".tmp"));   // (the stopped write removed its .tmp)
        assert(dir_list(sdir).empty());
        std::vector<BgWriter::Result> res;
        w.drain_done(res);
        assert(res.empty());   // (a cancelled write reports nothing)
    }

    // 4. the boundary: a claim that arrives after the write LANDED keeps the file (claim true - only a PENDING
    //    save is dropped; QFN indexes a landed file the same way, session_dir.cpp:457-460).  The slot commits to
    //    its file and the RAM copy goes: the handover never throws away a save that landed
    {
        SlotTable t;
        const size_t i = t.add(make_slot(1, "landed"));
        BgWriter::Options o;
        o.delay_s = 0.05;
        BgWriter w(std::move(o));
        const std::string path = (dir / "landed.bin").string();
        const auto data = t.slots()[i].data;
        const auto started = std::make_shared<std::atomic<bool>>(false);
        BgWriter::Job j;
        j.key = 104;
        j.bytes = data->size();
        j.write = file_writer(path, data, started, 0);
        assert(w.submit(j));
        t.mark_writing(i, 104, path);
        assert(within(5.0, [&] { return w.state(104) == State::yes; }));
        assert(w.claim(104));   // (the file is complete: the take commits the slot to it)
        t.to_disk(i, path);
        assert(t.slots()[i].state == SlotState::disk && t.slots()[i].data == nullptr);
        std::ifstream f(path, std::ios::binary);
        const std::string s((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
        assert(s == "landed");
        std::vector<BgWriter::Result> res;
        w.drain_done(res);
        assert(res.empty());   // (claim took the key's queued Result with it: no second report)
    }

    std::printf("ds4_turn_save_handover_test: OK\n");
    return 0;
}