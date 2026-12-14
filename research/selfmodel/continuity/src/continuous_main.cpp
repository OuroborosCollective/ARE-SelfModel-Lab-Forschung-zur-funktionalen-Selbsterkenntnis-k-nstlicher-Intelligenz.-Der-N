#include "continuity.hpp"
#include <iostream>
#include <filesystem>
#include <cstdlib>
#include <string>
#include <fstream>
#include <stdexcept>

static std::string file_sha(const std::string& path) {
  if(path.empty())return "";
  std::ifstream f(path,std::ios::binary);if(!f)throw std::runtime_error("cannot read output for hash");
  SHA256_CTX ctx;SHA256_Init(&ctx);char buf[65536];
  while(f){f.read(buf,sizeof(buf));std::streamsize n=f.gcount();if(n)SHA256_Update(&ctx,buf,static_cast<size_t>(n));}
  unsigned char dig[SHA256_DIGEST_LENGTH];SHA256_Final(dig,&ctx);
  constexpr char hex[]="0123456789abcdef";std::string out;
  for(unsigned char v:dig){out+=hex[v>>4];out+=hex[v&15];}return out;
}
// The ablation planner is read-only and binds its plan to the loaded checkpoint.
int main(int argc,char**argv) {
  try {
    std::string arm="adaptive_damage",snapshot="",resume="",observer="",receipt="";
    uint64_t seed=17,target=1000,checkpoint_every=1000,observer_every=100;
    int max_rounds=45,damage_interval=50000;
    bool freeze_learning_after_resume=false,plan_ablation=false,fork_continuation_rngs=false;
    uint64_t replicate_seed=0;
    int ablation_agent=-1,ablation_row=-1,ablation_col=-1;
    std::string ablation_layer;
    for(int i=1;i<argc;i++){
      std::string key=argv[i];
      if(key=="--freeze-learning-after-resume"){freeze_learning_after_resume=true;continue;}
      if(key=="--plan-ablation"){plan_ablation=true;continue;}
      if(i+1>=argc)throw std::invalid_argument("missing value for "+key);
      std::string value=argv[++i];
      if(key=="--arm")arm=value;
      else if(key=="--seed")seed=std::stoull(value);
      else if(key=="--target-episodes")target=std::stoull(value);
      else if(key=="--damage-interval")damage_interval=std::stoi(value);
      else if(key=="--max-rounds")max_rounds=std::stoi(value);
      else if(key=="--checkpoint-every")checkpoint_every=std::stoull(value);
      else if(key=="--snapshot")snapshot=value;
      else if(key=="--resume")resume=value;
      else if(key=="--observer-log")observer=value;
      else if(key=="--observe-every")observer_every=std::stoull(value);
      else if(key=="--receipt")receipt=value;
      else if(key=="--replicate-seed"){replicate_seed=std::stoull(value);fork_continuation_rngs=true;}
      else if(key=="--ablate-agent")ablation_agent=std::stoi(value);
      else if(key=="--ablate-layer")ablation_layer=value;
      else if(key=="--ablate-row")ablation_row=std::stoi(value);
      else if(key=="--ablate-col")ablation_col=std::stoi(value);
      else throw std::invalid_argument("unknown option "+key);
    }
    const bool any_ablation=ablation_agent>=0||!ablation_layer.empty()||ablation_row>=0||ablation_col>=0;
    const bool full_ablation=ablation_agent>=0&&!ablation_layer.empty()&&ablation_row>=0&&ablation_col>=0;
    if(any_ablation&&!full_ablation)throw std::invalid_argument("all four --ablate-* coordinates are required");
    if(plan_ablation&& (resume.empty()||any_ablation||freeze_learning_after_resume||fork_continuation_rngs))
      throw std::invalid_argument("--plan-ablation requires a checkpoint and no intervention flags");
    triad::ConnectionTarget ablation_target;
    const triad::ConnectionTarget* ablation_ptr=nullptr;
    if(full_ablation){
      int layer=ablation_layer=="w1"?1:(ablation_layer=="w2"?2:0);
      if(layer==0)throw std::invalid_argument("--ablate-layer must be w1 or w2");
      ablation_target={ablation_agent,layer,ablation_row,ablation_col,0.0};
      ablation_ptr=&ablation_target;
    }
    if(plan_ablation){
      bool learn=true,remember=true,damage=true;
      if(arm=="adaptive_intact")damage=false;
      else if(arm=="adaptive_amnesia")remember=false;
      else if(arm=="frozen_damage")learn=false;
      else if(arm!="adaptive_damage")throw std::invalid_argument("unknown arm");
      std::array<triad::Brain,3> brains={triad::Brain(0,seed,learn,remember,damage,max_rounds),
                                       triad::Brain(1,seed,learn,remember,damage,max_rounds),
                                       triad::Brain(2,seed,learn,remember,damage,max_rounds)};
      for(auto& brain:brains)brain.dynamic_memory=true;
      std::array<triad::FastRng,3> rngs={triad::FastRng(triad::seedmix(seed,0,3)),
                                        triad::FastRng(triad::seedmix(seed,1,3)),
                                        triad::FastRng(triad::seedmix(seed,2,3))};
      triad::Summary loaded;loaded.seed=seed;loaded.arm=arm;loaded.max_rounds=max_rounds;
      loaded.damage_interval=damage_interval;loaded.dynamic_memory_enabled=true;
      SHA256_CTX hasher{};triad::detail::read_checkpoint(resume,seed,loaded,brains,rngs,hasher);
      const auto selected=triad::select_strongest_active_connection(brains);
      const auto& brain=brains[selected.agent];
      std::cout<<std::setprecision(17)
        <<"{\"schema\":\"are-selfmodel-ablation-plan-1\",\"agent\":"<<selected.agent
        <<",\"layer\":\""<<(selected.layer==1?"w1":"w2")<<"\",\"row\":"<<selected.row
        <<",\"col\":"<<selected.col<<",\"weight_before\":"<<selected.weight
        <<",\"weights_sha256_before\":\""<<brain.weight_sha()
        <<"\",\"mask_sha256_before\":\""<<brain.mask_sha()<<"\"}\n";
      return 0;
    }
    auto summary=triad::simulate_continuous(seed,arm,target,max_rounds,damage_interval,
                             checkpoint_every,snapshot,observer,observer_every,resume,freeze_learning_after_resume,ablation_ptr,fork_continuation_rngs,replicate_seed);
    std::string out="{\"schema\":\"are-selfmodel-continuity-receipt-1\",\"summary\":"+summary.to_json()
                   +",\"snapshot_sha256\":\""+file_sha(snapshot)+"\",\"observer_sha256\":\""+file_sha(observer)+"\"}\\n";
    // Emit actual JSON newline, not escaped characters in the receipt file.
    out[out.size()-2]='\n';out.pop_back();
    if(!receipt.empty()){
      std::ofstream f(receipt,std::ios::out|std::ios::trunc);
      if(!f)throw std::runtime_error("cannot write receipt");f<<out;
    } else std::cout<<out;
    std::cerr<<"CONTINUITY_OK arm="<<arm<<" target="<<target<<" seconds="<<summary.elapsed_seconds
             <<" event_digest="<<summary.event_rolling_sha256<<"\n";
    return 0;
  }catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<"\n";return 2;}
}
