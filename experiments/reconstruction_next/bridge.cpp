#include "CausalClip.h"
#include "SideBudgetParallel.h"
extern "C" int causal_clip(const double* h,const double* x,double* y,unsigned n,int staged,double ceiling) noexcept {
    using E=skell::research::CausalClip;E e;E::Prototype k{};std::copy_n(h,k.size(),k.begin());if(!e.prepare(k,staged!=0,ceiling))return 0;
    for(unsigned i=0;i<n+e.latency();++i){double v=e.process(i<n?x[i]:0.);if(i>=e.latency())y[i-e.latency()]=v;}return 1;
}
extern "C" unsigned long long side_fast(const double* h,const double* x,const double* delta,double* y,unsigned n) noexcept {
    using E=skell::research::SideBudgetParallel;E e;E::Kernel k{};for(unsigned i=0;i<E::phases;++i)std::copy_n(h+i*E::width,E::width,k[i].begin());if(!e.prepare(k))return ~0ULL;
    for(unsigned i=0;i<n+E::latency;++i){auto z=e.process(i<n?x[2*i]:0.,i<n?x[2*i+1]:0.,i<n?delta[i]:0.);if(i>=E::latency){y[2*(i-E::latency)]=z[0];y[2*(i-E::latency)+1]=z[1];}}return e.baselineViolations();
}
