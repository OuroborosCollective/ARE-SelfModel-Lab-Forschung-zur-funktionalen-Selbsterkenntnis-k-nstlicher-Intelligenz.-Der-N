#include "continuity.hpp"
#include <cassert>
#include <cmath>
#include <iostream>

int main(){
    using namespace triad;
    Brain a(2,17,true,true,true,15);a.dynamic_memory=true;
    auto before=a.observe(INITIAL_HP,0);
    a.on_help(0,2);auto after=a.observe(INITIAL_HP,0);
    assert(after[3]>before[3]);
    for(int t=0;t<30;t++)a.on_help(0,2);
    double peak=a.observe(INITIAL_HP,0)[3];
    for(int t=0;t<100;t++)a.on_result(-1,50);
    assert(a.observe(INITIAL_HP,0)[3]<peak);
    assert(a.helped_by[0]==31);
    assert(a.observe(INITIAL_HP,0)[3]>0);

    // Long idle periods may drive a decaying signal into subnormal values and zero.
    // They must never produce NaN, infinity, or negative memory.
    for(int t=0;t<100000;t++){
        a.on_result(-1,50);
        for(int i=0;i<3;i++){
            assert(std::isfinite(a.helped_recent[i])&&a.helped_recent[i]>=0.0);
            assert(std::isfinite(a.harmed_recent[i])&&a.harmed_recent[i]>=0.0);
            assert(std::isfinite(a.helped_other_recent[i])&&a.helped_other_recent[i]>=0.0);
        }
    }
    assert(a.helped_by[0]==31);
    assert(a.observe(INITIAL_HP,0)[3]>=0.0);
    assert(std::isfinite(a.observe(INITIAL_HP,0)[3]));

    Brain original(2,17,true,true,true,15);
    for(int t=0;t<30;t++)original.on_help(0,2);
    assert(original.observe(INITIAL_HP,0)[3]==1.);
    std::cout<<"PASS dynamic social memory decays safely through long-run underflow while audit counts persist\n";
}
