#pragma once
#include <algorithm>
#include <cmath>
namespace skell::research {
// Independent piecewise-linear trajectory average; one previous input sample.
// Nominal half-sample centering, not a latency-free transparent replacement.
inline double intervalClip(double a,double b,double ceiling) noexcept {
    const double lo=std::min(a,b),hi=std::max(a,b),w=hi-lo;
    if(w==0.)return std::clamp(lo,-ceiling,ceiling);
    const double l=std::clamp(lo,-ceiling,ceiling),r=std::clamp(hi,-ceiling,ceiling);
    const double neg=std::max(0.,std::min(hi,-ceiling)-lo);
    const double pos=std::max(0.,hi-std::max(lo,ceiling));
    return -ceiling*(neg/w)+.5*(l+r)*((r-l)/w)+ceiling*(pos/w);
}
class IntervalClip {
public:
    explicit IntervalClip(double ceiling=0.5) noexcept : ceiling_(std::isfinite(ceiling)&&ceiling>0.&&ceiling<=1.?ceiling:.5) {}
    void reset() noexcept {prev_=0.;}
    double process(double x) noexcept {
        x=std::isfinite(x)?std::clamp(x,-64.,64.):0.;
        const double y=intervalClip(prev_,x,ceiling_);prev_=x;
        return std::clamp(y,-ceiling_,ceiling_);
    }
private:
    double prev_=0.,ceiling_;
};
}
