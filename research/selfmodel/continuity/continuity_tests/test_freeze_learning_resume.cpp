#include "continuity.hpp"
#include <cassert>
#include <filesystem>
#include <iostream>
#include <stdexcept>

int main(){
    namespace fs=std::filesystem;
    using namespace triad;
    const auto dir=fs::temp_directory_path()/"are-selfmodel-freeze-learning-regression";
    fs::remove_all(dir);
    fs::create_directories(dir);
    const auto source_path=(dir/"source.bin").string();
    const auto baseline_path=(dir/"baseline.bin").string();
    const auto frozen_path=(dir/"frozen.bin").string();
    const auto frozen_again_path=(dir/"frozen-again.bin").string();

    const auto source=simulate_continuous(17,"adaptive_damage",100,15,1000000,100,
                                          source_path,"",0,"");
    const auto baseline=simulate_continuous(17,"adaptive_damage",300,15,1000000,300,
                                            baseline_path,"",0,source_path);
    const auto frozen=simulate_continuous(17,"adaptive_damage",300,15,1000000,300,
                                          frozen_path,"",0,source_path,true);

    assert(!baseline.learning_frozen_after_resume);
    assert(frozen.learning_frozen_after_resume);
    bool baseline_weights_changed=false;
    for(int i=0;i<3;i++){
        assert(frozen.agents[i].weights_sha256==source.agents[i].weights_sha256);
        assert(frozen.agents[i].updates==source.agents[i].updates);
        if(baseline.agents[i].weights_sha256!=source.agents[i].weights_sha256)
            baseline_weights_changed=true;
    }
    assert(baseline_weights_changed);

    const auto frozen_again=simulate_continuous(17,"adaptive_damage",350,15,1000000,350,
                                                frozen_again_path,"",0,frozen_path,true);
    assert(frozen_again.learning_frozen_after_resume);
    for(int i=0;i<3;i++){
        assert(frozen_again.agents[i].weights_sha256==source.agents[i].weights_sha256);
        assert(frozen_again.agents[i].updates==source.agents[i].updates);
    }

    bool rejected=false;
    try{
        (void)simulate_continuous(17,"adaptive_damage",350,15,1000000,350,
                                  (dir/"bad-no-override.bin").string(),"",0,frozen_path);
    }catch(const std::runtime_error&){rejected=true;}
    assert(rejected);

    rejected=false;
    try{
        (void)simulate_continuous(17,"adaptive_damage",350,15,1000000,350,
                                  "","",0,"",true);
    }catch(const std::invalid_argument&){rejected=true;}
    assert(rejected);

    rejected=false;
    try{
        (void)simulate_continuous(17,"adaptive_amnesia",350,15,1000000,350,
                                  (dir/"bad-policy.bin").string(),"",0,source_path,true);
    }catch(const std::runtime_error&){rejected=true;}
    assert(rejected);

    fs::remove_all(dir);
    std::cout<<"PASS explicit post-resume learning freeze; other checkpoint policy mismatches remain rejected\n";
}
