#include "ReconstructionSide.h"
#include <cassert>
#include <iostream>
#include <random>
#include <vector>
using E=skell::research::ReconstructionSide;
int main(){
    E::Kernel k{};for(unsigned p=0;p<E::phases;++p){double sum=0.;for(unsigned j=0;j<E::width;++j){double t=double(j)-10.-double(p)/16.;double v=std::abs(t)<1e-12?1.:std::sin(3.141592653589793*t)/(3.141592653589793*t);k[p][j]=v*(.5+.5*std::cos(3.141592653589793*(j-10.)/11.));sum+=k[p][j];}for(auto& v:k[p])v/=sum;}
    std::mt19937 rng(902);std::uniform_real_distribution<double> u(-1.,1.);unsigned long long checks=0;
    for(unsigned n:{8000u,44100u,48000u,96000u,192000u}){
        E e;assert(e.prepare(k));std::vector<std::array<double,2>> x(n),y(n);for(auto& f:x)f={.1*u(rng),.1*u(rng)};
        for(unsigned i=0;i<n+E::latency;++i){auto f=i<n?x[i]:std::array<double,2>{};auto z=e.process(f[0],f[1],i<n?2*u(rng):0.);if(i>=E::latency)y[i-E::latency]=z;}
        assert(e.baselineViolations()==0);for(unsigned i=0;i<n;++i){assert(std::abs(y[i][0]+y[i][1]-x[i][0]-x[i][1])<1e-14);for(const auto& h:k)for(unsigned c=0;c<2;++c){double v=0.;for(unsigned j=0;j<E::width;++j){long s=long(i)+j-10;if(s>=0&&s<long(n))v+=h[j]*y[s][c];}assert(std::abs(v)<=.99+1e-12);++checks;}}
        e.reset();for(unsigned i=0;i<E::latency;++i)assert((e.process(i==0?.25:0.,0.,0.)==std::array<double,2>{}));assert((e.process(0.,0.,0.)==std::array<double,2>{.25,0.}));
    }
    std::cout<<checks<<" finite-kernel checks passed\n";
}
