#include "../experiments/BalancedDoubler.h"
#include <cassert>
#include <iostream>
#include <random>
#include <limits>
using skell::research::BalancedDoubler;
int main(){
    std::mt19937 rng(172);std::uniform_real_distribution<double> u(-1.,1.);
    unsigned long long n=0;
    for(unsigned fs:{8000u,44100u,48000u,96000u,192000u})for(unsigned ms:{7u,13u,21u}){
        BalancedDoubler a,b;const auto d=fs*ms/1000;assert(a.prepare(d,.5)&&b.prepare(d,0.));
        for(unsigned i=0;i<fs*2;++i){double l=u(rng),r=u(rng);auto y=a.process(l,r);assert(b.process(l,r)==(std::array<double,2>{l,r}));
            assert(std::abs(y[0]+y[1]-l-r)<1e-14);
            assert(std::max(std::abs(y[0]),std::abs(y[1]))<=std::max({.95,std::abs(l),std::abs(r)})+1e-14);++n;}
        a.reset();assert(a.prepare(d,.5));auto y=a.process(.5,.5);assert(std::abs(y[0]+y[1]-1.)<1e-14);
        for(unsigned i=1;i<d;++i){y=a.process(0.,0.);assert(y[0]==0.&&y[1]==0.);}
        y=a.process(0.,0.);assert(y[0]==-.125&&y[1]==.125);
        assert(!a.prepare(8192,.5));assert(!a.prepare(1,std::numeric_limits<double>::quiet_NaN()));
        y=a.process(std::numeric_limits<double>::infinity(),0.);assert(std::isfinite(y[0])&&std::isfinite(y[1]));
    }
    std::cout<<n<<" stereo frames, mono/headroom/dry invariants passed\n";
}
