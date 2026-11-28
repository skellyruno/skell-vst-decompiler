#include "FormantMatch.h"
extern "C" int match_formant(double fs,const double* from,const double* to,const double* x,double* y,unsigned n) noexcept {
    using E=skell::research::FormantMatch;E e;E::Model a{},b{};for(unsigned i=0;i<3;++i){a[i]={from[2*i],from[2*i+1]};b[i]={to[2*i],to[2*i+1]};}if(!e.prepare(fs,a,b))return 0;for(unsigned i=0;i<n;++i)y[i]=e.process(x[i]);return 1;
}
