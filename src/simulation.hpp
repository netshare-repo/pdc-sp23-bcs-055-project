// CSC334 Project 4 | Common deterministic SIR rules and output contract.
#pragma once
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace sir {
using Cell = int; // 0 susceptible, >0 infectious age, -1 recovered
using Grid = std::vector<Cell>;
using Counts = std::array<long long,3>;
struct Config {
    int rows=1000, cols=1000, steps=100, recovery=7, interval=5;
    int infection=25, initial=1; // integer percentages, 0..100
    uint64_t seed=42;
    std::string out; // output directory; empty = no files
};
inline unsigned long long number(const std::string& s) {
    if(s.empty() || s.find_first_not_of("0123456789")!=std::string::npos)
        throw std::runtime_error("Expected nonnegative integer: "+s);
    return std::stoull(s);
}
inline int integer(const std::string& s) {
    auto n=number(s); if(n>std::numeric_limits<int>::max()) throw std::runtime_error("Integer too large: "+s);
    return static_cast<int>(n);
}
inline void usage() {
    std::cout << "Options: --rows N --cols N --steps N --seed N --infection P --initial P\n"
                 "         --recovery N --interval K --out DIRECTORY (optional) --help\n"
                 "P is an integer percentage (0..100). Defaults: 1000x1000, 100 steps, seed 42,\n"
                 "infection 25%, initial 1%, recovery 7, interval 5.\n";
}
inline Config parse(int argc,char** argv) {
    Config c;
    for(int i=1;i<argc;++i) {
        std::string k=argv[i]; if(i+1==argc) throw std::runtime_error("Missing value for "+k);
        std::string v=argv[++i];
        if(k=="--rows") c.rows=integer(v); else if(k=="--cols") c.cols=integer(v);
        else if(k=="--steps") c.steps=integer(v); else if(k=="--seed") c.seed=number(v);
        else if(k=="--recovery") c.recovery=integer(v); else if(k=="--interval") c.interval=integer(v);
        else if(k=="--infection") c.infection=integer(v); else if(k=="--initial") c.initial=integer(v);
        else if(k=="--out") c.out=v; else throw std::runtime_error("Unknown option: "+k);
    }
    if(c.rows<1 || c.cols<1 || c.steps<0 || c.steps>=std::numeric_limits<int>::max() || c.recovery<1 || c.interval<1 || c.infection>100 || c.initial>100)
        throw std::runtime_error("Invalid simulation settings");
    if((static_cast<long long>(c.rows)+2)*c.cols>std::numeric_limits<int>::max())
        throw std::runtime_error("Grid exceeds supported MPI int-count limit");
    return c;
}
inline uint64_t mix(uint64_t x) {
    x+=0x9e3779b97f4a7c15ULL; x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL;
    x=(x^(x>>27))*0x94d049bb133111ebULL; return x^(x>>31);
}
// Stateless random draw: global cell ID, time, neighbor direction, seed. No rank dependence.
inline uint64_t random_value(uint64_t seed,uint64_t id,uint64_t step,uint64_t direction) {
    return mix(seed ^ mix(id) ^ mix(step+0xabc123ULL) ^ mix(direction+0xdef456ULL));
}
inline bool trial(uint64_t value,int percent) {
    // Use high 32 bits; integer threshold avoids floating-point variation across ranks.
    return (value>>32) < (static_cast<uint64_t>(percent)*(1ULL<<32))/100;
}
inline Cell initial_cell(const Config& c,int row,int col) {
    return trial(random_value(c.seed,static_cast<uint64_t>(row)*c.cols+col,0,4),c.initial)?1:0;
}
inline Cell update(Cell center,Cell up,Cell down,Cell left,Cell right,const Config& c,uint64_t id,int step) {
    if(center<0) return -1;
    if(center>0) return center>=c.recovery?-1:center+1;
    const Cell neighbors[4]={up,down,left,right};
    for(uint64_t d=0;d<4;++d)
        if(neighbors[d]>0 && trial(random_value(c.seed,id,step,d),c.infection)) return 1;
    return 0;
}
inline void add(Counts& count,Cell v) { ++count[v==0?0:v>0?1:2]; }
inline Counts count_rows(const Grid& g,int start,int end,int cols) {
    Counts counts{};
    for(int r=start;r<end;++r) for(int col=0;col<cols;++col) add(counts,g[static_cast<size_t>(r)*cols+col]);
    return counts;
}
// Both programs use identical halo-padded storage. Missing external neighbors are noninfectious.
inline void update_rows(const Grid& old,Grid& next,int first,int last,int offset,const Config& c,int step,Counts& counts) {
    for(int r=first;r<=last;++r) {
        const size_t base=static_cast<size_t>(r)*c.cols;
        const uint64_t global=static_cast<uint64_t>(offset+r-1)*c.cols;
        for(int col=0;col<c.cols;++col) {
            size_t i=base+col;
            Cell v=update(old[i],old[i-c.cols],old[i+c.cols],col?old[i-1]:0,
                col+1<c.cols?old[i+1]:0,c,global+col,step);
            next[i]=v; add(counts,v);
        }
    }
}
inline Grid initialize(const Config& c,int local_rows,int offset) {
    Grid g(static_cast<size_t>(local_rows+2)*c.cols,0);
    for(int r=1;r<=local_rows;++r) for(int col=0;col<c.cols;++col)
        g[static_cast<size_t>(r)*c.cols+col]=initial_cell(c,offset+r-1,col);
    return g;
}
struct Sample { int step; Counts counts; };
struct Timing { double total=0,compute=0,halo=0,stats=0,gather=0; };
inline bool sampled(int step,const Config& c) { return step==0 || step==c.steps || step%c.interval==0; }
inline uint64_t checksum(const Cell* g,size_t n) {
    uint64_t h=14695981039346656037ULL;
    for(size_t i=0;i<n;++i) { h^=static_cast<uint32_t>(g[i]); h*=1099511628211ULL; }
    return h;
}
inline double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
inline void output(const Config& c,const std::string& mode,int ranks,const Cell* grid,const std::vector<Sample>& stats,const Timing& t) {
    auto hash=checksum(grid,static_cast<size_t>(c.rows)*c.cols); auto end=stats.back().counts;
    std::cout<<"Mode: "<<mode<<" | Ranks: "<<ranks<<" | Grid: "<<c.rows<<"x"<<c.cols<<" | Steps: "<<c.steps<<"\n";
    std::cout<<"Final S="<<end[0]<<" I="<<end[1]<<" R="<<end[2]<<" | Checksum: "<<hash<<"\n";
    std::cout<<std::setprecision(12)<<"RESULT,"<<mode<<','<<ranks<<','<<c.rows<<','<<c.cols<<','<<c.steps<<','<<hash<<','
             <<end[0]<<','<<end[1]<<','<<end[2]<<','<<t.total<<','<<t.compute<<','<<t.halo<<','<<t.stats<<','<<t.gather<<'\n';
    if(c.out.empty()) return;
    std::filesystem::create_directories(c.out);
    auto open=[&](const char* name) { std::ofstream f(std::filesystem::path(c.out)/name); if(!f) throw std::runtime_error("Cannot write output"); return f; };
    auto sf=open("statistics.csv"); sf<<"step,susceptible,infected,recovered\n";
    for(const auto& s:stats) sf<<s.step<<','<<s.counts[0]<<','<<s.counts[1]<<','<<s.counts[2]<<'\n';
    auto gf=open("final_grid.csv");
    for(int r=0;r<c.rows;++r) { for(int col=0;col<c.cols;++col) { if(col) gf<<','; gf<<grid[static_cast<size_t>(r)*c.cols+col]; } gf<<'\n'; }
    auto mf=open("metadata.txt"); mf<<"mode="<<mode<<"\nranks="<<ranks<<"\nrows="<<c.rows<<"\ncols="<<c.cols<<"\nsteps="<<c.steps<<"\nseed="<<c.seed<<"\ninfection="<<c.infection<<"\ninitial="<<c.initial<<"\nrecovery="<<c.recovery<<"\ninterval="<<c.interval<<"\nchecksum="<<hash<<"\n";
    if(!sf || !gf || !mf) throw std::runtime_error("Output write failed");
}
} // namespace sir
