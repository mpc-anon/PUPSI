#include "volePSI/RsPsi.h"
#include "volePSI/fileBased.h"
#include "coproto/Socket/AsioSocket.h"
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <thread>

int main(int argc, char** argv) {
    try {
        if (argc != 8) throw std::runtime_error("role input output stats address ssp threads required");
        const bool receiver = std::stoi(argv[1]) == 1;
        const auto ssp = std::stoull(argv[6]);
        const auto threads = std::stoull(argv[7]);
        auto input = volePSI::readSet(argv[2], volePSI::FileType::Csv, false);
        coproto::Socket socket;
        auto now = [] { return std::chrono::steady_clock::now(); };
        auto begin = now();
        if (receiver) socket = coproto::asioConnect(argv[5], true);
        else {
            for (unsigned attempt = 0;; ++attempt) {
                try { socket = coproto::asioConnect(argv[5], false); break; }
                catch (...) { if (attempt == 499) throw; std::this_thread::sleep_for(std::chrono::milliseconds(10)); }
            }
        }
        double connect = std::chrono::duration<double>(now() - begin).count();
        oc::u64 peerSize;
        macoro::sync_wait(socket.send(input.size()));
        macoro::sync_wait(socket.recv(peerSize));
        begin = now();
        std::vector<oc::u64> intersection;
        if (receiver) {
            volePSI::RsPsiReceiver psi;
            psi.init(peerSize, input.size(), ssp, oc::sysRandomSeed(), false, threads);
            macoro::sync_wait(psi.run(input, socket));
            macoro::sync_wait(socket.flush());
            intersection = std::move(psi.mIntersection);
        } else {
            volePSI::RsPsiSender psi;
            psi.init(input.size(), peerSize, ssp, oc::sysRandomSeed(), false, threads);
            macoro::sync_wait(psi.run(input, socket));
            macoro::sync_wait(socket.flush());
        }
        double core = std::chrono::duration<double>(now() - begin).count();
        if (receiver) {
            std::ifstream in(argv[2]);
            std::vector<std::string> lines;
            for (std::string line; std::getline(in,line);) lines.push_back(line);
            std::ofstream out(argv[3]);
            if (!out) throw std::runtime_error("cannot write receiver output");
            for (auto index : intersection) out << lines.at(index) << '\n';
        }
        std::ofstream stats(argv[4]);
        if (!stats) throw std::runtime_error("cannot write metrics");
        stats << std::setprecision(12) << "{\"core_seconds\":" << core
              << ",\"connect_seconds\":" << connect
              << ",\"sent_bytes\":" << socket.bytesSent()
              << ",\"received_bytes\":" << socket.bytesReceived()
              << ",\"ssp\":" << ssp << ",\"threads\":" << threads
              << ",\"default_mult_type\":" << static_cast<int>(oc::DefaultMultType)
              << ",\"set_size\":" << input.size()
              << ",\"peer_size\":" << peerSize;
        if (receiver) stats << ",\"intersection_size\":" << intersection.size();
        stats << "}\n";
        std::cout << "RR22 completed; receiver=" << receiver << "; n=" << input.size() << '\n';
        return 0;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
