#include "IntervalClip.h"
extern "C" void interval_render(const double* x,double* y,unsigned n,double ceiling) noexcept {
    skell::research::IntervalClip clip(ceiling);
    for(unsigned i=0;i<n;++i)y[i]=clip.process(x[i]);
}
#include "BalancedDoubler.h"
extern "C" int doubler_render(const double* x,double* y,unsigned n,unsigned delay,double amount,double ceiling) noexcept {
    skell::research::BalancedDoubler engine;
    if(!engine.prepare(delay,amount,ceiling))return 0;
    for(unsigned i=0;i<n;++i){const auto v=engine.process(x[2*i],x[2*i+1]);y[2*i]=v[0];y[2*i+1]=v[1];}
    return 1;
}
