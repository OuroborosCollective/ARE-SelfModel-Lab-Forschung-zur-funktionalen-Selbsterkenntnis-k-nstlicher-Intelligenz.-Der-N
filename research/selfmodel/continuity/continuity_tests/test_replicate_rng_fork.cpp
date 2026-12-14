#include "continuity.hpp"
#include <cassert>
#include <filesystem>
#include <iostream>
using namespace triad;
static std::array<Brain,3> load_state(const std::string& path,std::array<FastRng,3>& rngs){
  std::array<Brain,3> brains={Brain(0,17,true,true,true,15),Brain(1,17,true,true,true,15),Brain(2,17,true,true,true,15)};
  for(auto& brain:brains)brain.dynamic_memory=true;
  rngs={FastRng(seedmix(17,0,3)),FastRng(seedmix(17,1,3)),FastRng(seedmix(17,2,3))};
  Summary summary;summary.seed=17;summary.arm="adaptive_damage";summary.max_rounds=15;summary.damage_interval=1000000;summary.dynamic_memory_enabled=true;
  SHA256_CTX hasher{};detail::read_checkpoint(path,17,summary,brains,rngs,hasher);return brains;
}
int main(){
  namespace fs=std::filesystem;const auto dir=fs::temp_directory_path()/"are-selfmodel-replicate-rng-fork";
  fs::remove_all(dir);fs::create_directories(dir);const auto checkpoint=(dir/"source.bin").string();
  (void)simulate_continuous(17,"adaptive_damage",100,15,1000000,100,checkpoint,"",0,"");
  std::array<FastRng,3> ra={FastRng(1),FastRng(2),FastRng(3)},rb={FastRng(1),FastRng(2),FastRng(3)},rc={FastRng(1),FastRng(2),FastRng(3)};auto a=load_state(checkpoint,ra);auto b=load_state(checkpoint,rb);auto c=load_state(checkpoint,rc);
  const auto weights=a[0].weight_sha()+a[1].weight_sha()+a[2].weight_sha();
  const auto masks=a[0].mask_sha()+a[1].mask_sha()+a[2].mask_sha();
  const auto updates=a[0].updates+a[1].updates+a[2].updates;
  const auto lesions=a[0].lesions+a[1].lesions+a[2].lesions;
  const auto ha=reseed_continuation_rngs(a,ra,101),hb=reseed_continuation_rngs(b,rb,101),hc=reseed_continuation_rngs(c,rc,202);
  assert(ha==hb&&ha!=hc);
  for(int i=0;i<3;i++){
    assert(ra[i].state==rb[i].state&&a[i].lesion_rng.state==b[i].lesion_rng.state);
    assert(ra[i].state!=rc[i].state&&a[i].lesion_rng.state!=c[i].lesion_rng.state);
    assert(a[i].weight_sha()==c[i].weight_sha()&&a[i].mask_sha()==c[i].mask_sha());
  }
  assert(a[0].weight_sha()+a[1].weight_sha()+a[2].weight_sha()==weights);
  assert(a[0].mask_sha()+a[1].mask_sha()+a[2].mask_sha()==masks);
  assert(a[0].updates+a[1].updates+a[2].updates==updates);
  assert(a[0].lesions+a[1].lesions+a[2].lesions==lesions);
  bool rejected=false;try{(void)reseed_continuation_rngs(a,ra,0);}catch(const std::invalid_argument&){rejected=true;}assert(rejected);
  fs::remove_all(dir);std::cout<<"PASS matched post-resume RNG forks preserve model state and separate replicate streams\n";
}
