#pragma once
#include <algorithm>
#include <array>
#include <cmath>
namespace skell::research {
// Four-to-sixteen-times interpolation/clip stage, not a full oversampling engine.
// One 4x-rate input sample yields four high-rate samples; alignment is delayed by
// four 4x-rate input samples (one base-rate sample), excluding external filters.
class StagedClip {
public:
    static constexpr unsigned inputLatency=4;
    void reset() noexcept {history_.fill(0.);head_=0;}
    std::array<double,4> process(double x,double ceiling=.5) noexcept {
        x=std::isfinite(x)?std::clamp(x,-64.,64.):0.;
        ceiling=std::isfinite(ceiling)&&ceiling>0.&&ceiling<=1.?ceiling:.5;
        history_[head_]=x;const unsigned first=(head_+1)&7;
        std::array<double,4> y{};y[0]=std::clamp(history_[(first+3)&7],-ceiling,ceiling);
        for(unsigned p=1;p<4;++p){double v=0.;for(unsigned j=0;j<8;++j)v+=weights[p-1][j]*history_[(first+j)&7];y[p]=std::clamp(v,-ceiling,ceiling);}
        head_=first;return y;
    }
private:
    static constexpr double weights[3][8]={
        {-495./262144,5005./262144,-27027./262144,225225./262144,75075./262144,-19305./262144,4095./262144,-429./262144},
        {-5./2048,49./2048,-245./2048,1225./2048,1225./2048,-245./2048,49./2048,-5./2048},
        {-429./262144,4095./262144,-19305./262144,75075./262144,225225./262144,-27027./262144,5005./262144,-495./262144}};
    std::array<double,8> history_{};unsigned head_=0;
};
}
