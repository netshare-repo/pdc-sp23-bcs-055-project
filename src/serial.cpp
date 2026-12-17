// CSC334 Project 4 | Serial reference implementation (no MPI communication).
#include "simulation.hpp"
int main(int argc,char** argv) {
    using namespace sir;
    try {
        if(argc==2 && std::string(argv[1])=="--help") { usage(); return 0; }
        Config c=parse(argc,argv);
        auto old=initialize(c,c.rows,0); Grid next(old.size(),0);
        std::vector<Sample> stats; stats.reserve(static_cast<size_t>(c.steps)+1);
        stats.push_back({0,count_rows(old,1,c.rows+1,c.cols)});
        Timing t; double start=now();
        for(int step=1;step<=c.steps;++step) {
            Counts counts{}; double a=now();
            update_rows(old,next,1,c.rows,0,c,step,counts);
            old.swap(next); t.compute+=now()-a;
            // Reference records every step, even when MPI reports at intervals.
            a=now(); stats.push_back({step,counts}); t.stats+=now()-a;
        }
        t.total=now()-start;
        output(c,"serial",1,old.data()+c.cols,stats,t);
        return 0;
    } catch(const std::exception& e) { std::cerr<<"Error: "<<e.what()<<'\n'; return 1; }
}
