#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
namespace skell::research {
// Finite-kernel side-injection budget. The baseline must itself meet the ceiling.
// Only the proposed side injection is attenuated; mono stays unchanged at delay 20.
class ReconstructionSide {
public:
    static constexpr unsigned latency=20, width=21, phases=16;
    using Kernel=std::array<std::array<double,width>,phases>;
    bool prepare(const Kernel& k,double ceiling=.99) noexcept {
        if(!std::isfinite(ceiling)||ceiling<=0.||ceiling>1.)return false;
        for(const auto& row:k)for(double v:row)if(!std::isfinite(v)||std::abs(v)>2.)return false;
        kernel_=k;ceiling_=ceiling;l1_=0.;
        for(const auto& row:k){double sum=0.;for(double v:row)sum+=std::abs(v);l1_=std::max(l1_,sum);}
        reset();return true;
    }
    void reset() noexcept {ring_.fill({});head_=0;bad_=0;}
    unsigned long long baselineViolations() const noexcept {return bad_;}
    std::array<double,2> process(double l,double r,double delta) noexcept {
        auto safe=[](double x){return std::isfinite(x)?std::clamp(x,-64.,64.):0.;};
        ring_[head_]={safe(l),safe(r),safe(delta),1.};
        const unsigned oldest=(head_+1)%width;
        double cap=1.;
        double maxInput=0.;for(const auto& f:ring_)maxInput=std::max(maxInput,std::max(std::abs(f.l),std::abs(f.r))+std::abs(f.d));
        // Exact quiet-window early-out: all admissible gains are safe by the L1 bound.
        if(maxInput*l1_>ceiling_-1e-12)for(const auto& h:kernel_){
            double left=0.,right=0.,pos=0.,neg=0.;
            for(unsigned j=0;j<width;++j){const auto& f=ring_[(oldest+j)%width];const double k=h[j],v=k*f.d;
                left+=k*f.l;right+=k*f.r;pos+=std::max(0.,v);neg+=std::max(0.,-v);}
            if(std::max(std::abs(left),std::abs(right))>ceiling_){++bad_;cap=0.;continue;}
            if(pos>0.)cap=std::min(cap,std::max(0.,std::min(ceiling_-left,ceiling_+right))/pos);
            if(neg>0.)cap=std::min(cap,std::max(0.,std::min(ceiling_+left,ceiling_-right))/neg);
        }
        for(auto& f:ring_)f.g=std::min(f.g,cap);
        const auto f=ring_[oldest];const double v=f.d*f.g;head_=oldest;
        return {f.l+v,f.r-v};
    }
private:
    struct Frame {double l=0.,r=0.,d=0.,g=1.;};
    Kernel kernel_{};std::array<Frame,width> ring_{};unsigned head_=0;unsigned long long bad_=0;double ceiling_=.99,l1_=0.;
};
}
