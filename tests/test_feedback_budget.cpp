#include "../experiments/StatefulStereoMod.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>
using E=skell::research::StatefulStereoMod;
int main(){
    std::puts("rate,case,frames,baseline_peak,bounded_peak,baseline_over,bounded_over,relative_rms");
    for(unsigned fs:{8000u,44100u,48000u,96000u,192000u}) for(unsigned scenario=0;scenario<5;++scenario){
        E a,b,c;assert(a.prepare(fs));assert(b.prepare(fs,true));assert(c.prepare(fs,true));
        E::Controls p{7.4,3,.91,1.57,.92,.5,.25,.95};
        if(scenario==4){p.mix=0.;}
        assert(a.setTarget(p)&&b.setTarget(p)&&c.setTarget(p));a.reset();b.reset();c.reset();
        std::mt19937 rng(421+scenario);std::uniform_real_distribution<double> u(-1.,1.);
        double ap=0,bp=0,err=0,energy=0;unsigned ao=0,bo=0;
        const unsigned n=2*fs;
        std::vector<std::array<double,2>> input(n),targetOutput(n);
        for(unsigned i=0;i<n;++i){
            const double t=double(i)/fs;
            const double l=std::sin(6.283185307179586*53*t),r=std::sin(6.283185307179586*79*t+.8);
            if(scenario==0)input[i]={.003*l,.002*r};
            else if(scenario==1)input[i]={l,r};
            else if(scenario==2)input[i]={u(rng),u(rng)};
            else if(scenario==3)input[i]={i<fs?(.94+.06*l):0.,i<fs?(-.94+.06*r):0.};
            else input[i]={u(rng),u(rng)};
        }
        auto controls=[&](unsigned i){auto q=p;if(scenario==2){q.feedback=.92*std::sin(i*.0007);q.cross=.5+.5*std::cos(i*.0003);q.center=10+3*std::sin(i*.00017);q.depth=q.center-.3;}return q;};
        for(unsigned i=0;i<n;++i){
            if(i%997==0){auto q=controls(i);assert(a.setTarget(q)&&b.setTarget(q));}
            auto x=input[i];auto y=a.process(x[0],x[1]);auto z=b.process(x[0],x[1]);targetOutput[i]=z;
            for(unsigned ch=0;ch<2;++ch){
                assert(std::isfinite(y[ch])&&std::isfinite(z[ch]));
                ap=std::max(ap,std::abs(y[ch]));bp=std::max(bp,std::abs(z[ch]));ao+=std::abs(y[ch])>1.+1e-12;bo+=std::abs(z[ch])>1.+1e-12;
                err+=(y[ch]-z[ch])*(y[ch]-z[ch]);energy+=y[ch]*y[ch];
                if(scenario==0)assert(y[ch]==z[ch]);
                if(scenario==4)assert(z[ch]==x[ch]||std::abs(x[ch])<1e-25);
            }
        }
        // Same control schedule, different block partition; no hidden reset.
        for(unsigned start=0;start<n;start+=127)for(unsigned i=start;i<std::min(n,start+127);++i){
            if(i%997==0)assert(c.setTarget(controls(i)));
            assert(c.process(input[i][0],input[i][1])==targetOutput[i]);
        }
        assert(bo==0);std::printf("%u,%u,%u,%.12g,%.12g,%u,%u,%.12g\n",fs,scenario,n,ap,bp,ao,bo,std::sqrt(err/std::max(energy,1e-30)));
    }
}
