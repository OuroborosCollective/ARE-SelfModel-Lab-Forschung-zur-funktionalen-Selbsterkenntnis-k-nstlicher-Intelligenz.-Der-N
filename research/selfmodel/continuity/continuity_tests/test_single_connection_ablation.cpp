#include "continuity.hpp"
#include <cassert>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <stdexcept>

using namespace triad;

static std::array<Brain,3> load_state(const std::string& path){
    std::array<Brain,3> brains={Brain(0,17,true,true,true,15),Brain(1,17,true,true,true,15),Brain(2,17,true,true,true,15)};
    for(auto& brain:brains)brain.dynamic_memory=true;
    std::array<FastRng,3> rngs={FastRng(seedmix(17,0,3)),FastRng(seedmix(17,1,3)),FastRng(seedmix(17,2,3))};
    Summary summary;summary.seed=17;summary.arm="adaptive_damage";summary.max_rounds=15;
    summary.damage_interval=1000000;summary.dynamic_memory_enabled=true;
    SHA256_CTX hasher{};
    detail::read_checkpoint(path,17,summary,brains,rngs,hasher);
    return brains;
}

static int mask_difference_count(const std::array<Brain,3>& a,const std::array<Brain,3>& b){
    int differences=0;
    for(int agent=0;agent<3;agent++){
        for(int row=0;row<H;row++)for(int col=0;col<F;col++)
            differences+=a[agent].m1[row][col]!=b[agent].m1[row][col];
        for(int row=0;row<A;row++)for(int col=0;col<H;col++)
            differences+=a[agent].m2[row][col]!=b[agent].m2[row][col];
    }
    return differences;
}

int main(){
    namespace fs=std::filesystem;
    const auto dir=fs::temp_directory_path()/"are-selfmodel-single-ablation-regression";
    fs::remove_all(dir);fs::create_directories(dir);
    const auto source_path=(dir/"source.bin").string();
    const auto result_path=(dir/"ablated.bin").string();
    (void)simulate_continuous(17,"adaptive_damage",100,15,1000000,100,source_path,"",0,"");

    auto original=load_state(source_path);
    const auto target=select_strongest_active_connection(original);
    auto modified=original;
    const auto record=apply_single_ablation(modified,target);
    assert(record.applied);
    assert(record.agent==target.agent&&record.layer==target.layer);
    assert(record.row==target.row&&record.col==target.col);
    assert(record.weight_before==target.weight&&std::isfinite(record.weight_before));
    assert(record.weights_sha256_before!=record.weights_sha256_after);
    assert(record.mask_sha256_before!=record.mask_sha256_after);
    assert(mask_difference_count(original,modified)==1);
    assert(modified[target.agent].lesions==original[target.agent].lesions+1);
    if(target.layer==1){
        assert(!modified[target.agent].m1[target.row][target.col]);
        assert(modified[target.agent].w1[target.row][target.col]==0.0);
    }else{
        assert(!modified[target.agent].m2[target.row][target.col]);
        assert(modified[target.agent].w2[target.row][target.col]==0.0);
    }
    for(int i=0;i<3;i++)if(i!=target.agent){
        assert(modified[i].mask_sha()==original[i].mask_sha());
        assert(modified[i].weight_sha()==original[i].weight_sha());
    }

    auto reloaded=load_state(source_path);
    const auto repeated=select_strongest_active_connection(reloaded);
    assert(repeated.agent==target.agent&&repeated.layer==target.layer);
    assert(repeated.row==target.row&&repeated.col==target.col);
    assert(repeated.weight==target.weight);

    const auto summary=simulate_continuous(17,"adaptive_damage",101,15,1000000,101,
                                           result_path,"",0,source_path,false,&target);
    assert(summary.ablation.applied);
    assert(summary.ablation.agent==target.agent&&summary.ablation.layer==target.layer);
    assert(summary.ablation.row==target.row&&summary.ablation.col==target.col);
    assert(summary.ablation.weight_before==target.weight);
    assert(summary.ablation.weights_sha256_before==record.weights_sha256_before);
    assert(summary.ablation.mask_sha256_before==record.mask_sha256_before);
    assert(summary.ablation.weights_sha256_after==record.weights_sha256_after);
    assert(summary.ablation.mask_sha256_after==record.mask_sha256_after);
    assert(summary.to_json().find("\"ablation\":{\"applied\":true")!=std::string::npos);

    bool rejected=false;
    try{(void)simulate_continuous(17,"adaptive_damage",101,15,1000000,101,"","",0,"",false,&target);}
    catch(const std::invalid_argument&){rejected=true;}
    assert(rejected);

    rejected=false;
    try{(void)simulate_continuous(17,"adaptive_damage",101,15,1000000,101,
                                 (dir/"combined.bin").string(),"",0,source_path,true,&target);}
    catch(const std::invalid_argument&){rejected=true;}
    assert(rejected);

    fs::remove_all(dir);
    std::cout<<"PASS deterministic strongest-connection plan and exactly-one-bit initial ablation\n";
}
