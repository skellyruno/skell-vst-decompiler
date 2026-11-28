#include "FormantMatch.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <random>
using E=skell::research::FormantMatch;
int main(){std::mt19937 rng(51);std::uniform_real_distribution<double> u(-.01,.01);unsigned long long checks=0;double maxError=0.;
    for(double fs:{8000.,44100.,48000.,96000.,192000.}){E::Model a{{{450.,120.},{1350.,160.},{2500.,210.}}};E e,f;assert(e.prepare(fs,a,a)&&f.prepare(fs,a,a));for(unsigned i=0;i<100000;++i){double x=u(rng);auto y=e.process(x);maxError=std::max(maxError,std::abs(x-y));assert(std::abs(x-y)<1e-10);assert(y==f.process(x));++checks;}e.reset();assert(std::abs(e.process(.001)-.001)<1e-14);assert(!e.prepare(fs,{{{450.,-1.},{1350.,160.},{2500.,210.}}},a));assert(std::isfinite(e.process(std::numeric_limits<double>::quiet_NaN())));}
    std::printf("identity %llu frames, max error %.12g\n",checks,maxError);
}
