#include "ReconstructionSide.h"
extern "C" unsigned long long side_render(const double* kernel,const double* x,const double* delta,double* y,unsigned n) noexcept {
    using E=skell::research::ReconstructionSide; E e;E::Kernel k{};
    for(unsigned p=0;p<E::phases;++p)for(unsigned j=0;j<E::width;++j)k[p][j]=kernel[p*E::width+j];
    if(!e.prepare(k))return ~0ULL;
    for(unsigned i=0;i<n+E::latency;++i){auto z=e.process(i<n?x[2*i]:0.,i<n?x[2*i+1]:0.,i<n?delta[i]:0.);if(i>=E::latency){y[2*(i-E::latency)]=z[0];y[2*(i-E::latency)+1]=z[1];}}
    return e.baselineViolations();
}
#include "StagedClip.h"
extern "C" void clip_render(const double* x,double* y,unsigned n) noexcept {
    using E=skell::research::StagedClip; E e;
    for(unsigned i=0;i<n+E::inputLatency;++i){auto z=e.process(i<n?x[i]:0.);if(i>=E::inputLatency)for(unsigned p=0;p<4;++p)y[4*(i-E::inputLatency)+p]=z[p];}
}
