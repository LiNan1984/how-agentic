"""Native GiGPO with complete tool instructions and separate task-level traces."""
import argparse
import hashlib
import json
import os
import signal
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
STUDY=HERE.parent
UP=ROOT/'reference/verl-agent'
sys.path.insert(0,str(UP))
sys.path.insert(0,str(ROOT))
from resource_data import dataset_root

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['plan','train','evaluate'],default='plan')
    p.add_argument('--output',type=Path)
    p.add_argument('--checkpoint',type=Path)
    p.add_argument('--split',choices=['dev','test'],default='dev')
    a=p.parse_args()
    if a.mode!='evaluate' and (a.checkpoint or a.split=='test'):
        p.error('Checkpoint/test options are evaluation-only')
    if a.mode!='plan' and (a.output is None or a.output.exists()):
        p.error('Use a new --output directory')
    from omegaconf import OmegaConf
    # Resolve resource paths inside this copy; training hyperparameters stay fixed.
    config_text=(STUDY/'returns-scale.yaml').read_text(encoding='utf-8')
    config_text=config_text.replace('/root/autodl-tmp/how-agentic/chapter08-current', str(ROOT))
    config=OmegaConf.create(config_text)
    data = dataset_root() if a.mode != 'plan' else ROOT.parents[3]/'resources/chapter08/datasets'
    OmegaConf.update(config, 'data.train_files', str(data/'returns-native-v3/train.parquet'))
    OmegaConf.update(config, 'env.returns.data_root', str(data/'returns-v3'))
    model_path=os.environ.get('CH08_RETURNS_MODEL', str(ROOT/'models/returns-base'))
    for field in ['actor_rollout_ref.model.path', 'critic.model.tokenizer_path', 'reward_model.model.input_tokenizer']:
        OmegaConf.update(config, field, model_path)

    for key,value in {
        'data.max_prompt_length':6144,'data.max_response_length':256,
        'data.val_files':str(data/'returns-native-v3'/f'{a.split}.parquet'),
        'data.val_batch_size':192 if a.split=='dev' else 384,
        'actor_rollout_ref.model.use_remove_padding':True,
        'actor_rollout_ref.rollout.max_model_len':6400,
        'actor_rollout_ref.rollout.prompt_length':6144,
        'actor_rollout_ref.rollout.response_length':256,
        'actor_rollout_ref.rollout.max_num_seqs':32,
        'actor_rollout_ref.actor.ppo_micro_batch_size_per_gpu':1,
        'trainer.total_training_steps':96,'trainer.test_freq':8,'trainer.save_freq':8,
        'trainer.max_actor_ckpt_to_keep':None,'trainer.val_only':a.mode=='evaluate',
        'trainer.experiment_name':'returns_protocol_v2_gigpo',
        'env.returns.evaluation_split':a.split,
    }.items(): OmegaConf.update(config,key,value,force_add=True)
    if a.checkpoint:
        checkpoint=a.checkpoint.resolve()
        if not (checkpoint/'actor').is_dir(): p.error('Expected a native global_step checkpoint')
        config.trainer.resume_mode='resume_path';config.trainer.resume_from_path=str(checkpoint)
    if a.mode=='plan':
        print(json.dumps({'protocol':'v3-scale','train_cases':3072,'dev_cases':192,
                          'test_cases':384,'training_steps':96,'cases_per_batch':4,
                          'trajectories_per_case':8,'checkpoints_every':8,
                          'heldout_rule':'Choose on dev before evaluating test'},indent=2));return
    import torch
    if not torch.cuda.is_available(): raise RuntimeError('GPU required')
    a.output.mkdir(parents=True)
    os.environ.update(HF_HUB_OFFLINE='1',HF_DATASETS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    trace=str(a.output.resolve()/'episodes')
    os.environ['RETURNS_TRACE_DIR']=trace
    settings=a.output.resolve()/'early-stop-config.json'
    settings.write_text(json.dumps({'split':a.split,'validation_cases':192 if a.split=='dev' else 384,
        'minimum_steps':24,'patience':3,'maximum_steps':96,'evaluation_every':8},indent=2))
    os.environ['CH08_RETURNS_STUDY']=str(settings)
    env={'PYTHONPATH':str(HERE)+os.pathsep+str(UP),'RETURNS_TRACE_DIR':trace,'PYTHONUNBUFFERED':'1',
         'HF_HUB_OFFLINE':'1','HF_DATASETS_OFFLINE':'1','TOKENIZERS_PARALLELISM':'false'}
    env['CH08_RETURNS_STUDY']=str(settings)
    config.ray_init.runtime_env.env_vars=env
    config.ray_init._temp_dir='/tmp/ch08-returns-v3-ray'
    config.trainer.default_local_dir=str(a.output.resolve())
    config.trainer.validation_data_dir=str(a.output.resolve()/'validation')
    config.trainer.rollout_data_dir=str(a.output.resolve()/'rollouts')
    if a.split=='test':
        from native_adapter import ReturnsBatch
        import pyarrow as pa
        import pyarrow.parquet as pq
        core=ReturnsBatch(data/'returns-v3','test',1)
        rows=[{'data_source':'returns_v1','ability':'returns_processing',
               'prompt':[{'role':'user','content':c['opening']}],
               'env_kwargs':{'case_id':cid,'split':'test','fingerprint':core.fingerprint},
               'extra_info':{'case_id':cid,'split':'test','need_tools_kwargs':False}}
              for cid,c in core.cases.items()]
        test_file=Path(config.data.val_files)
        if test_file.exists(): assert pq.read_table(test_file).to_pylist()==rows
        else: pq.write_table(pa.Table.from_pylist(rows),test_file)
    receipt={'protocol':'v3-scale','mode':a.mode,'split':a.split,'source_sha256':{},'data_sha256':{}}
    for file in HERE.glob('*.py'):
        receipt['source_sha256'][file.name]=hashlib.sha256(file.read_bytes()).hexdigest()
    for name in ['train','dev',a.split]:
        file=data/'returns-v3'/f'{name}.jsonl'
        receipt['data_sha256'][name]=hashlib.sha256(file.read_bytes()).hexdigest()
    (a.output/'protocol.json').write_text(json.dumps(receipt,indent=2))
    OmegaConf.save(config,a.output/'resolved.yaml',resolve=True)
    from native_adapter import install
    install()
    import ray
    if ray.is_initialized(): raise RuntimeError('Existing Ray instance')
    def terminate(*_): raise KeyboardInterrupt('Supervisor requested a graceful stop')
    signal.signal(signal.SIGTERM,terminate)
    try:
        from verl.trainer.main_ppo import run_ppo
        run_ppo(config)
    finally:
        if ray.is_initialized(): ray.shutdown()

if __name__=='__main__': main()
