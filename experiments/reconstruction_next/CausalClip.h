#pragma once
#include "StagedClip.h"
#include <algorithm>
#include <array>
#include <cmath>
namespace skell::research {
// Fixed causal reference: shared 16x windowed-sinc prototype and decimator.
// 4x uses the matching subset of interpolation phases, then StagedClip.
// Coefficients are supplied at prepare; no allocations on process path.
class CausalClip {
public:
    static constexpr unsigned span=32, taps=2*span+1, highTaps=2*span*16+1;
    static constexpr unsigned directLatency=2*span, stagedLatency=2*span+1;
    using Prototype=std::array<double,highTaps>;
    bool prepare(const Prototype& h,bool staged,double ceiling=.5) noexcept {
        if(!std::isfinite(ceiling)||ceiling<=0||ceiling>1)return false;
        for(unsigned i=0;i<highTaps;++i)if(!std::isfinite(h[i])||std::abs(h[i])>1||std::abs(h[i]-h[highTaps-1-i])>0.)return false;
        for(unsigned p=0;p<16;++p)for(unsigned j=0;j<taps;++j)interp_[p][j]=16*j+p<highTaps?16*h[16*j+p]:0.;
        dec_=h;staged_=staged;ceiling_=ceiling;reset();return true;
    }
    unsigned latency() const noexcept {return staged_?stagedLatency:directLatency;}
    void reset() noexcept {in_.fill(0);out_.fill(0);ih_=0;oh_=0;stage_.reset();}
    double process(double x) noexcept {
        x=std::isfinite(x)?std::clamp(x,-64.,64.):0.;
        ih_=(ih_+taps-1)%taps;in_[ih_]=in_[ih_+taps]=x;
        // At phase 0, current high-rate sample completes the output convolution.
        double result=0.;const unsigned phases=staged_?4:16;
        for(unsigned p=0;p<phases;++p){double v=0.;const auto& c=interp_[staged_?p*4:p];
            for(unsigned j=0;j<taps;++j)v+=c[j]*in_[ih_+j];
            if(staged_){auto z=stage_.process(v,ceiling_);for(unsigned q=0;q<4;++q){push(z[q]);if(p==0&&q==0)result=decimate();}}
            else {push(std::clamp(v,-ceiling_,ceiling_));if(p==0)result=decimate();}
        }
        return result;
    }
private:
    void push(double x) noexcept {oh_=(oh_+highTaps-1)%highTaps;out_[oh_]=out_[oh_+highTaps]=x;}
    double decimate() const noexcept {double v=dec_[highTaps/2]*out_[oh_+highTaps/2];for(unsigned j=0;j<highTaps/2;++j)v+=dec_[j]*(out_[oh_+j]+out_[oh_+highTaps-1-j]);return v;}
    std::array<std::array<double,taps>,16> interp_{};Prototype dec_{};
    std::array<double,2*taps> in_{};std::array<double,2*highTaps> out_{};
    unsigned ih_=0,oh_=0;bool staged_=false;double ceiling_=.5;StagedClip stage_{};
};
}
