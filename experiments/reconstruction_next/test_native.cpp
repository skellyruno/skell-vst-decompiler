#include "CausalClip.h"
#include "SideBudgetFast.h"
#include "SideBudgetParallel.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <random>
#include <vector>
using namespace skell::research;
static ReconstructionSide::Kernel kernel(){ReconstructionSide::Kernel k{};for(unsigned p=0;p<16;++p){double sum=0;for(unsigned j=0;j<21;++j){double t=double(j)-10.-double(p)/16.;double v=std::abs(t)<1e-12?1.:std::sin(3.141592653589793*t)/(3.141592653589793*t);k[p][j]=v*(.5+.5*std::cos(3.141592653589793*(j-10.)/11.));sum+=k[p][j];}for(auto& v:k[p])v/=sum;}return k;}
int main(){
    CausalClip::Prototype h{};double sum=0;for(unsigned i=0;i<h.size();++i){double t=double(i)-512.;h[i]=(t==0?1./16.:std::sin(3.141592653589793*t/16.)/(3.141592653589793*t))*(.5+.5*std::cos(3.141592653589793*t/512.));sum+=h[i];}for(unsigned i=0;i<=h.size()/2;++i){double v=(h[i]+h[h.size()-1-i])/(2*sum);h[i]=h[h.size()-1-i]=v;}
    for(bool mode:{false,true}){CausalClip a,b;assert(a.prepare(h,mode)&&b.prepare(h,mode));double peak=0;unsigned peakAt=0;for(unsigned i=0;i<200;++i){double v=a.process(i==0?.1:0.);if(std::abs(v)>peak){peak=std::abs(v);peakAt=i;}}assert(peakAt==a.latency());a.reset();std::mt19937 rng(21);std::uniform_real_distribution<double> u(-2,2);for(unsigned i=0;i<100000;++i){double x=u(rng);assert(a.process(x)==b.process(x));}assert(std::isfinite(a.process(std::numeric_limits<double>::quiet_NaN())));}
    std::mt19937 rng(52);std::uniform_real_distribution<double> u(-1,1);auto k=kernel();unsigned long long count=0,violations=0;
    for(double fs:{8000.,44100.,48000.,96000.,192000.})for(unsigned scenario=0;scenario<3;++scenario){ReconstructionSide a;SideBudgetFast b;SideBudgetParallel c;assert(a.prepare(k)&&b.prepare(k)&&c.prepare(k));for(unsigned i=0;i<fs;++i){double l=(scenario==2?1.2:.15)*u(rng),r=(scenario==2?1.2:.15)*u(rng),d=(scenario==0?.02:1.5)*u(rng);auto x=a.process(l,r,d),y=b.process(l,r,d);assert(x==y&&x==c.process(l,r,d));++count;}assert(a.baselineViolations()==b.baselineViolations()&&a.baselineViolations()==c.baselineViolations());violations+=b.baselineViolations();}
    std::printf("native exact parity %llu frames, hostile baseline violations %llu\n",count,violations);assert(violations>0);
}
