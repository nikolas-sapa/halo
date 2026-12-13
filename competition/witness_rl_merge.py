import argparse
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoProcessor

MODEL='mistralai/Ministral-3-8B-Instruct-2512-BF16'
REV='fb3313d27dd71163eb24636a1845883489b542f2'

def load_source(source,revision=None):
    kwargs={'torch_dtype':torch.bfloat16,'device_map':'cpu'}
    if revision: kwargs['revision']=revision
    return AutoModelForImageTextToText.from_pretrained(source,**kwargs)

def merge_adapter(base_source,adapter,out,revision=None,processor_source=None,processor_revision=None):
    model=load_source(base_source,revision)
    adapted=PeftModel.from_pretrained(model,adapter)
    merged=adapted.merge_and_unload()
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    merged.save_pretrained(out,safe_serialization=True)
    processor_kwargs={'revision':processor_revision} if processor_revision else {}
    processor=AutoProcessor.from_pretrained(processor_source or base_source,**processor_kwargs)
    processor.save_pretrained(out)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('mode',choices=['pilot','rl']); ap.add_argument('adapter'); ap.add_argument('out'); ap.add_argument('--base'); a=ap.parse_args()
    if a.mode=='pilot': merge_adapter(a.base or MODEL,a.adapter,a.out,REV,MODEL,REV)
    else: merge_adapter(a.base or '/rl-artifacts/witness-merged-base',a.adapter,a.out)
if __name__=='__main__': main()
