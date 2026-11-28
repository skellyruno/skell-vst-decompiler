#include "StagedClip.h"
#include <cassert>
#include <iostream>
#include <random>
#include <vector>
using E=skell::research::StagedClip;
int main(){
    std::mt19937 rng(825);std::uniform_real_distribution<double> u(-1.,1.);E e;std::vector<double>x(100000);for(auto& v:x)v=u(rng);
    double err=0.;unsigned long long checks=0;
    for(unsigned i=0;i<x.size()+E::inputLatency;++i){auto y=e.process(i<x.size()?x[i]:0.);if(i<E::inputLatency)continue;long n=long(i)-E::inputLatency;
        for(unsigned p=0;p<4;++p){double expected=0.;for(long j=-3;j<=4;++j){double w=1.;for(long k=-3;k<=4;++k)if(k!=j)w*=(double(p)/4.-k)/double(j-k);if(n+j>=0&&n+j<long(x.size()))expected+=w*x[n+j];}expected=std::clamp(expected,-.5,.5);err=std::max(err,std::abs(y[p]-expected));assert(std::abs(y[p]-expected)<2e-15);++checks;}}
    e.reset();for(unsigned i=0;i<32;++i){auto y=e.process(.125);if(i>=7)for(auto v:y)assert(v==.125);}
    std::cout<<checks<<" stage oracle checks; max error "<<err<<"\n";
}
