#pragma once
#include <algorithm>
#include <array>
#include <cmath>
namespace skell::research {
// Known-pole causal envelope correction. Independent experiment, not a pitch shifter.
// Poles must be estimated elsewhere. Static settings, no input lookahead.
class FormantMatch {
public:
    struct Resonance {double hz,bw;};
    using Model=std::array<Resonance,3>;
    static bool valid(double fs,const Model& model) noexcept {
        if(!std::isfinite(fs)||fs<8000||fs>192000)return false;
        for(unsigned i=0;i<3;++i){const auto p=model[i];if(!std::isfinite(p.hz)||!std::isfinite(p.bw)||p.hz<150||p.hz>=.42*fs||p.bw<40||p.bw>1000||(i&&p.hz<=model[i-1].hz))return false;}return true;
    }
    bool prepare(double fs,const Model& from,const Model& to) noexcept {
        if(!valid(fs,from)||!valid(fs,to))return false;
        std::array<Section,3> next{};
        for(unsigned i=0;i<3;++i){auto p=denominator(fs,from[i]),q=denominator(fs,to[i]);const double gain=(1.+q[0]+q[1])/(1.+p[0]+p[1]);if(!std::isfinite(gain)||gain<.1||gain>10.)return false;next[i].b=p;next[i].a=q;next[i].gain=gain;}
        sections_=next;return true;
    }
    void reset() noexcept {for(auto& s:sections_)s.x1=s.x2=s.y1=s.y2=0.;}
    double process(double x) noexcept {
        x=std::isfinite(x)?std::clamp(x,-16.,16.):0.;
        for(auto& s:sections_){const double y=s.gain*(x+s.b[0]*s.x1+s.b[1]*s.x2)-s.a[0]*s.y1-s.a[1]*s.y2;s.x2=s.x1;s.x1=tiny(x);s.y2=s.y1;s.y1=tiny(y);x=y;}
        return x;
    }
private:
    static double tiny(double x) noexcept{return std::abs(x)<1e-25?0.:x;}
    static std::array<double,2> denominator(double fs,Resonance p) noexcept {
        constexpr double pi=3.14159265358979323846;const double r=std::exp(-pi*p.bw/fs);return {-2.*r*std::cos(2.*pi*p.hz/fs),r*r};
    }
    struct Section {std::array<double,2> b{},a{};double gain=1.,x1=0.,x2=0.,y1=0.,y2=0.;};
    std::array<Section,3> sections_{};
};
}
