#include <juce_audio_processors/juce_audio_processors.h>
#include "../CausalClip.h"
#include "../SideBudgetParallel.h"
using namespace skell::research;
namespace {
constexpr double pi=3.14159265358979323846;
double i0(double x){double sum=1.,term=1.;for(unsigned n=1;n<=30;++n){term*=x*x/(4.*n*n);sum+=term;}return sum;}
double sinc(double x){return std::abs(x)<1e-15?1.:std::sin(pi*x)/(pi*x);}
std::vector<double> filter(unsigned span,unsigned factor){std::vector<double> h(2*span*factor+1);const unsigned center=span*factor;double sum=0.;for(unsigned i=0;i<=center;++i){const double t=(double(i)-center)/center;const double v=sinc((double(i)-center)/factor)/factor*i0(9.*std::sqrt(std::max(0.,1.-t*t)))/i0(9.);h[i]=h[h.size()-1-i]=v;sum+=i==center?v:2*v;}for(auto& v:h)v/=sum;return h;}
struct Fixture final:juce::AudioProcessor {
    Fixture():AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true).withOutput("Output",juce::AudioChannelSet::stereo(),true)),params(*this,nullptr,"RESEARCH",layout()) {setLatencySamples(65);}
    static juce::AudioProcessorValueTreeState::ParameterLayout layout(){juce::AudioProcessorValueTreeState::ParameterLayout p;p.add(std::make_unique<juce::AudioParameterChoice>(juce::ParameterID{"mode",1},"Mode",juce::StringArray{"Dry","Direct 16x","Staged 16x","Sample bounded stereo","Reconstruction stereo"},0));p.add(std::make_unique<juce::AudioParameterFloat>(juce::ParameterID{"drive",1},"Drive",juce::NormalisableRange<float>{0.0f,12.0f,.01f},6.0f));p.add(std::make_unique<juce::AudioParameterFloat>(juce::ParameterID{"width",1},"Width",juce::NormalisableRange<float>{0,1,.001f},.5f));return p;}
    const juce::String getName()const override{return "Skell DSP Research AB";}
    bool acceptsMidi()const override{return false;}bool producesMidi()const override{return false;}bool isMidiEffect()const override{return false;}
    double getTailLengthSeconds()const override{return .04;}
    int getNumPrograms()override{return 1;}int getCurrentProgram()override{return 0;}void setCurrentProgram(int)override{}const juce::String getProgramName(int)override{return {}; }void changeProgramName(int,const juce::String&)override{}
    bool hasEditor()const override{return false;}juce::AudioProcessorEditor* createEditor()override{return nullptr;}
    bool isBusesLayoutSupported(const BusesLayout& l)const override{return l.getMainInputChannelSet()==juce::AudioChannelSet::stereo()&&l.getMainOutputChannelSet()==juce::AudioChannelSet::stereo();}
    void prepareToPlay(double fs,int)override{rate=fs;valid=fs>=8000&&fs<=192000;auto h=filter(32,16);CausalClip::Prototype proto{};std::copy(h.begin(),h.end(),proto.begin());for(auto& e:direct)valid=e.prepare(proto,false)&&valid;for(auto& e:stage)valid=e.prepare(proto,true)&&valid;auto q=filter(10,16);SideBudgetParallel::Kernel k{};for(unsigned p=0;p<16;++p)for(unsigned j=0;j<21;++j){int i=160+int(p)-16*(int(j)-10);if(i>=0&&i<int(q.size()))k[p][j]=16*q[unsigned(i)];}valid=sideGuard.prepare(k)&&valid;delay=unsigned(std::clamp(std::round(fs*.013),1.,8191.));reset();}
    void releaseResources()override{}
    void reset()override{for(auto& e:direct)e.reset();for(auto& e:stage)e.reset();sideGuard.reset();midHistory.fill(0.);outputHistory.fill({});mh=oh=0;lastMode=-1;}
    using juce::AudioProcessor::processBlock;
    void processBlock(juce::AudioBuffer<float>& b,juce::MidiBuffer&)override{
        juce::ScopedNoDenormals noDenormals;int mode=valid?int(params.getRawParameterValue("mode")->load()):0;
        // Research fixture only: mode changes intentionally reset all histories. Use separate instances for A/B.
        if(mode!=lastMode){reset();lastMode=mode;}
        const double drive=std::pow(10.,params.getRawParameterValue("drive")->load()/20.);const double amount=params.getRawParameterValue("width")->load();auto* l=b.getWritePointer(0);auto* r=b.getWritePointer(1);
        for(int n=0;n<b.getNumSamples();++n){double x=std::isfinite(l[n])?l[n]:0.,y=std::isfinite(r[n])?r[n]:0.;std::array<double,2> z{x,y};unsigned extra=65;
            if(mode==1){z={direct[0].process(x*drive),direct[1].process(y*drive)};extra=1;}
            else if(mode==2){z={stage[0].process(x*drive),stage[1].process(y*drive)};extra=0;}
            else if(mode==3||mode==4){const double m=.5*(x+y),s=.5*(x-y),d=midHistory[(mh+8192-delay)&8191];midHistory[mh]=m;mh=(mh+1)&8191;const double lim=std::max({.95,std::abs(x),std::abs(y)})-std::abs(m);const double proposed=std::clamp(s-.5*amount*(d-m),-lim,lim);if(mode==3)z={m+proposed,m-proposed};else{z=sideGuard.process(x,y,proposed-s);extra=45;}}
            outputHistory[oh]=z;z=outputHistory[(oh+128-extra)&127];oh=(oh+1)&127;l[n]=float(z[0]);r[n]=float(z[1]);}
    }
    void getStateInformation(juce::MemoryBlock& dest)override{if(auto xml=params.copyState().createXml())copyXmlToBinary(*xml,dest);}
    void setStateInformation(const void* data,int size)override{if(auto xml=getXmlFromBinary(data,size))if(xml->hasTagName(params.state.getType()))params.replaceState(juce::ValueTree::fromXml(*xml));}
    juce::AudioProcessorValueTreeState params;std::array<CausalClip,2> direct{},stage{};SideBudgetParallel sideGuard{};std::array<double,8192> midHistory{};std::array<std::array<double,2>,128> outputHistory{};double rate=48000;unsigned delay=624,mh=0,oh=0;int lastMode=-1;bool valid=false;
};
}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new Fixture;}
