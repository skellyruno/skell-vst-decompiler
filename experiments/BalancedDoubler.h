#pragma once
#include <algorithm>
#include <array>
#include <cmath>
namespace skell::research {
// Fixed integer delay, no feedback, no extra dry-path latency. Prepare off audio thread.
class BalancedDoubler {
public:
    bool prepare(unsigned delay,double amount,double ceiling=0.95) noexcept {
        if(delay==0||delay>=8192||!std::isfinite(amount)||amount<0.||amount>1.||!std::isfinite(ceiling)||ceiling<=0.||ceiling>1.)return false;
        delay_=delay;amount_=amount;ceiling_=ceiling;reset();return true;
    }
    void reset() noexcept {history_.fill(0.);head_=0;}
    std::array<double,2> process(double l,double r) noexcept {
        l=safe(l);r=safe(r);
        const double mid=.5*(l+r),side=.5*(l-r);
        const double delayed=history_[(head_+8192-delay_)&8191];history_[head_]=mid;head_=(head_+1)&8191;
        if(amount_==0.)return {l,r};
        // Do not reduce original headroom or alter mid. Bound only new side content.
        const double limit=std::max({ceiling_,std::abs(l),std::abs(r)})-std::abs(mid);
        const double s=std::clamp(side-.5*amount_*(delayed-mid),-limit,limit);
        return {mid+s,mid-s};
    }
private:
    static double safe(double x) noexcept {return std::isfinite(x)?std::clamp(x,-64.,64.):0.;}
    std::array<double,8192> history_{};unsigned head_=0,delay_=1;double amount_=0.,ceiling_=.95;
};
}
