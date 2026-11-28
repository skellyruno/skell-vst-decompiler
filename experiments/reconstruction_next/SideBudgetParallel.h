#pragma once
#include "ReconstructionSide.h"
namespace skell::research {
// Same finite-kernel budget, mirrored contiguous SoA histories.
class SideBudgetParallel {
public:
    static constexpr unsigned latency=20,width=21,phases=16;
    using Kernel=ReconstructionSide::Kernel;
    bool prepare(const Kernel& k,double ceiling=.99) noexcept {
        if(!std::isfinite(ceiling)||ceiling<=0||ceiling>1)return false;
        for(const auto& row:k)for(double v:row)if(!std::isfinite(v)||std::abs(v)>2)return false;
        for(unsigned p=0;p<phases;++p)for(unsigned j=0;j<width;++j)kernel_[j][p]=k[p][j];
        ceiling_=ceiling;l1_=0;
        for(const auto& row:k){double s=0;for(double v:row)s+=std::abs(v);l1_=std::max(l1_,s);}
        reset();return true;
    }
    void reset() noexcept {l_.fill(0);r_.fill(0);d_.fill(0);g_.fill(1);m_.fill(0);head_=0;bad_=0;}
    unsigned long long baselineViolations() const noexcept{return bad_;}
    std::array<double,2> process(double l,double r,double delta) noexcept {
        auto safe=[](double x){return std::isfinite(x)?std::clamp(x,-64.,64.):0.;};
        l=safe(l);r=safe(r);delta=safe(delta);
        l_[head_]=l_[head_+width]=l;r_[head_]=r_[head_+width]=r;d_[head_]=d_[head_+width]=delta;g_[head_]=1;
        m_[head_]=std::max(std::abs(l),std::abs(r))+std::abs(delta);
        const unsigned oldest=(head_+1)%width;double cap=1;
        double mx=0;for(double v:m_)mx=std::max(mx,v);
        if(mx*l1_>ceiling_-1e-12){
            std::array<double,phases> L{},R{},P{},N{};
            for(unsigned j=0;j<width;++j){const double leftSample=l_[oldest+j],rightSample=r_[oldest+j],d=d_[oldest+j];
                for(unsigned p=0;p<phases;++p){const double k=kernel_[j][p],v=k*d;L[p]+=k*leftSample;R[p]+=k*rightSample;P[p]+=std::max(0.,v);N[p]+=std::max(0.,-v);}}
            for(unsigned p=0;p<phases;++p){const double left=L[p],right=R[p],pos=P[p],neg=N[p];
            if(std::max(std::abs(left),std::abs(right))>ceiling_){++bad_;cap=0;continue;}
            if(pos>0)cap=std::min(cap,std::max(0.,std::min(ceiling_-left,ceiling_+right))/pos);
            if(neg>0)cap=std::min(cap,std::max(0.,std::min(ceiling_+left,ceiling_-right))/neg);
        }
        }
        if(cap<1)for(auto& v:g_)v=std::min(v,cap);
        const double v=d_[oldest]*g_[oldest];head_=oldest;return {l_[oldest]+v,r_[oldest]-v};
    }
private:
    std::array<std::array<double,phases>,width> kernel_{};std::array<double,2*width> l_{},r_{},d_{};std::array<double,width> g_{},m_{};
    unsigned head_=0;unsigned long long bad_=0;double ceiling_=.99,l1_=0;
};
}
