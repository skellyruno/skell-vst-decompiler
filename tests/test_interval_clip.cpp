#include "../experiments/IntervalClip.h"
#include <cassert>
#include <iostream>
#include <limits>
#include <random>
using namespace skell::research;
int main(){
    assert(intervalClip(-1.,1.,.5)==0.);
    assert(intervalClip(.1,.3,.5)==.2);
    assert(intervalClip(1.,2.,.5)==.5);
    assert(intervalClip(-2.,-1.,.5)==-.5);
    assert(std::abs(intervalClip(0.,1.,.5)-.375)<1e-15);
    assert(std::abs(intervalClip(-1.,0.,.5)+.375)<1e-15);
    std::mt19937 rng(311);std::uniform_real_distribution<double> u(-4.,4.);
    double maxError=0.;
    for(unsigned i=0;i<20000;++i){
        double a=u(rng),b=u(rng),c=.01+.99*std::abs(u(rng))/4.;
        double y=intervalClip(a,b,c),sum=0.;
        for(unsigned j=0;j<2048;++j)sum+=std::clamp(a+(b-a)*(j+.5)/2048.,-c,c);
        maxError=std::max(maxError,std::abs(y-sum/2048.));
        assert(std::abs(y)<=c+1e-14);assert(y==intervalClip(b,a,c));
        assert(std::abs(y+intervalClip(-a,-b,c))<1e-14);
    }
    assert(maxError<2e-6);
    IntervalClip a,b;
    for(unsigned i=0;i<100000;++i){double x=u(rng);assert(a.process(x)==b.process(x));}
    assert(std::isfinite(a.process(std::numeric_limits<double>::quiet_NaN())));
    a.reset();assert(a.process(0.)==0.);
    std::cout<<"20000 integral comparisons; max midpoint quadrature error "<<maxError<<"\n";
}
