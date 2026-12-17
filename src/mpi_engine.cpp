// CSC334 Project 4 | Shared MPI engine; compile with NONBLOCKING=0 or 1.
#include <mpi.h>
#include "simulation.hpp"
#ifndef NONBLOCKING
#define NONBLOCKING 0
#endif
int main(int argc,char** argv) {
    using namespace sir;
    MPI_Init(&argc,&argv);
    int rank,p; MPI_Comm_rank(MPI_COMM_WORLD,&rank); MPI_Comm_size(MPI_COMM_WORLD,&p);
    Config c; int ok=1;
    if(rank==0) {
        try {
            if(argc==2 && std::string(argv[1])=="--help") { usage(); ok=2; }
            else { c=parse(argc,argv); if(p>c.rows) throw std::runtime_error("Rank count must not exceed grid rows"); }
        } catch(const std::exception& e) { std::cerr<<"Error: "<<e.what()<<'\n'; ok=0; }
    }
    MPI_Bcast(&ok,1,MPI_INT,0,MPI_COMM_WORLD);
    if(ok!=1) { MPI_Finalize(); return ok==2?0:1; }
    try {
        int settings[7]={c.rows,c.cols,c.steps,c.recovery,c.interval,c.infection,c.initial};
        MPI_Bcast(settings,7,MPI_INT,0,MPI_COMM_WORLD);
        c.rows=settings[0]; c.cols=settings[1]; c.steps=settings[2]; c.recovery=settings[3];
        c.interval=settings[4]; c.infection=settings[5]; c.initial=settings[6];
        MPI_Bcast(&c.seed,1,MPI_UINT64_T,0,MPI_COMM_WORLD);
        // First remainder ranks receive one extra row; all ranks compute same layout.
        std::vector<int> counts(p), displs(p); int offset=0;
        for(int r=0;r<p;++r) { counts[r]=(c.rows/p+(r<c.rows%p))*c.cols; displs[r]=offset; offset+=counts[r]; }
        int local=counts[rank]/c.cols, global_row=displs[rank]/c.cols;
        Grid old=initialize(c,local,global_row), next(old.size(),0);
        Grid full; if(rank==0) full.resize(static_cast<size_t>(c.rows)*c.cols);
        int up=rank?rank-1:MPI_PROC_NULL, down=rank+1<p?rank+1:MPI_PROC_NULL;
        std::vector<Sample> samples; if(rank==0) samples.reserve(static_cast<size_t>(c.steps/c.interval)+2);
        auto local_counts=count_rows(old,1,local+1,c.cols); Counts global{};
        MPI_Reduce(local_counts.data(),global.data(),3,MPI_LONG_LONG_INT,MPI_SUM,0,MPI_COMM_WORLD);
        if(rank==0) samples.push_back({0,global});
        Timing t; MPI_Barrier(MPI_COMM_WORLD); double start=MPI_Wtime();
        for(int step=1;step<=c.steps;++step) {
            local_counts={}; double a=MPI_Wtime();
            // Tags distinguish upward (10) and downward (11) messages.
            Cell* top=old.data(); Cell* first=top+c.cols;
            Cell* last=top+static_cast<size_t>(local)*c.cols; Cell* bottom=last+c.cols;
#if NONBLOCKING
            MPI_Request req[4];
            MPI_Irecv(top,c.cols,MPI_INT,up,11,MPI_COMM_WORLD,&req[0]);
            MPI_Irecv(bottom,c.cols,MPI_INT,down,10,MPI_COMM_WORLD,&req[1]);
            MPI_Isend(first,c.cols,MPI_INT,up,10,MPI_COMM_WORLD,&req[2]);
            MPI_Isend(last,c.cols,MPI_INT,down,11,MPI_COMM_WORLD,&req[3]);
            t.halo+=MPI_Wtime()-a;
            // Interior does not read receive buffers. Old send buffers are read-only.
            a=MPI_Wtime(); update_rows(old,next,2,local-1,global_row,c,step,local_counts);
            t.compute+=MPI_Wtime()-a;
            a=MPI_Wtime(); MPI_Waitall(4,req,MPI_STATUSES_IGNORE); t.halo+=MPI_Wtime()-a;
            a=MPI_Wtime(); update_rows(old,next,1,1,global_row,c,step,local_counts);
            if(local>1) update_rows(old,next,local,local,global_row,c,step,local_counts);
#else
            MPI_Sendrecv(first,c.cols,MPI_INT,up,10,bottom,c.cols,MPI_INT,down,10,MPI_COMM_WORLD,MPI_STATUS_IGNORE);
            MPI_Sendrecv(last,c.cols,MPI_INT,down,11,top,c.cols,MPI_INT,up,11,MPI_COMM_WORLD,MPI_STATUS_IGNORE);
            t.halo+=MPI_Wtime()-a;
            a=MPI_Wtime(); update_rows(old,next,1,local,global_row,c,step,local_counts);
#endif
            old.swap(next); t.compute+=MPI_Wtime()-a;
            if(sampled(step,c)) {
                a=MPI_Wtime(); MPI_Reduce(local_counts.data(),global.data(),3,MPI_LONG_LONG_INT,MPI_SUM,0,MPI_COMM_WORLD);
                if(rank==0) samples.push_back({step,global});
                t.stats+=MPI_Wtime()-a;
            }
        }
        t.total=MPI_Wtime()-start;
        // Gather full final state (including infection ages); report this cost separately.
        MPI_Barrier(MPI_COMM_WORLD); double a=MPI_Wtime();
        MPI_Gatherv(old.data()+c.cols,counts[rank],MPI_INT,rank==0?full.data():nullptr,counts.data(),displs.data(),MPI_INT,0,MPI_COMM_WORLD);
        t.gather=MPI_Wtime()-a;
        double gather_max=0; MPI_Reduce(&t.gather,&gather_max,1,MPI_DOUBLE,MPI_MAX,0,MPI_COMM_WORLD);
        struct { double time; int rank; } mine{t.total,rank}, slow{};
        MPI_Allreduce(&mine,&slow,1,MPI_DOUBLE_INT,MPI_MAXLOC,MPI_COMM_WORLD);
        double parts[3]={t.compute,t.halo,t.stats}; MPI_Bcast(parts,3,MPI_DOUBLE,slow.rank,MPI_COMM_WORLD);
        if(rank==0) { t.total=slow.time; t.compute=parts[0]; t.halo=parts[1]; t.stats=parts[2]; t.gather=gather_max;
            output(c,NONBLOCKING?"nonblocking":"blocking",p,full.data(),samples,t); }
        MPI_Finalize(); return 0;
    } catch(const std::exception& e) { std::cerr<<"Rank "<<rank<<": "<<e.what()<<'\n'; MPI_Abort(MPI_COMM_WORLD,1); return 1; }
}
