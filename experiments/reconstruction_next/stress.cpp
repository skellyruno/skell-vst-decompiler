#include "SideBudgetFast.h"
#include "SideBudgetParallel.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <random>
#include <vector>
using namespace skell::research;
static ReconstructionSide::Kernel kernel(){ReconstructionSide::Kernel k{};for(unsigned p=0;p<16;++p){double sum=0;for(unsigned j=0;j<21;++j){double t=double(j)-10.-double(p)/16.;double v=std::abs(t)<1e-12?1.:std::sin(3.141592653589793*t)/(3.141592653589793*t);k[p][j]=v*(.5+.5*std::cos(3.141592653589793*(j-10.)/11.));sum+=k[p][j];}for(auto& v:k[p])v/=sum;}return k;}
template<class E> void run(const char* name,unsigned instances,unsigned block,unsigned scenario,unsigned seconds=1){
    constexpr unsigned fs=192000;auto k=kernel();std::vector<E> engines(instances);for(auto& e:engines)assert(e.prepare(k));const unsigned frames=fs*seconds;std::vector<std::array<double,3>> x(frames);std::mt19937 rng(81);std::uniform_real_distribution<double> u(-1,1);for(auto& f:x)f={.18*u(rng),.18*u(rng),(scenario?.9:.02)*u(rng)};
    unsigned count=0,miss=0;double total=0,worst=0,sum=0;std::vector<double> times;times.reserve(frames/block+1);
    for(unsigned i=0;i<frames;i+=block){const unsigned n=std::min(block,frames-i);auto begin=std::chrono::steady_clock::now();for(auto& e:engines)for(unsigned j=i;j<i+n;++j){auto y=e.process(x[j][0],x[j][1],x[j][2]);sum+=y[0]+y[1];}double t=std::chrono::duration<double>(std::chrono::steady_clock::now()-begin).count();total+=t;worst=std::max(worst,t);miss+=t>double(n)/fs;++count;times.push_back(t);}
    unsigned long long bad=0;for(auto& e:engines)bad+=e.baselineViolations();assert(bad==0&&std::isfinite(sum));std::sort(times.begin(),times.end());std::printf("%s,%u,%u,%u,%u,%u,%.9g,%.9g,%.9g,%.9g\n",name,instances,block,scenario,count,miss,total,worst*1e6,times[99*times.size()/100]*1e6,sum);
}
int main(int argc,char**){std::puts("engine,instances,block,loud,callbacks,misses,total_sec,worst_us,p99_us,checksum");if(argc>1){for(unsigned b:{64u,128u})run<SideBudgetParallel>("parallel10s",8,b,1,10);return 0;}for(unsigned n:{1u,4u,8u})for(unsigned b:{64u,128u})for(unsigned s:{0u,1u}){run<ReconstructionSide>("original",n,b,s);run<SideBudgetFast>("fast",n,b,s);run<SideBudgetParallel>("parallel",n,b,s);}}
