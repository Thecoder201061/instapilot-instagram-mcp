"""Non-publishing preflight. Report availability without printing credentials."""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from .core import HOME


def inspect():
    checks = {'python_3_11_or_newer':sys.version_info>=(3,11),
              'ffmpeg':bool(shutil.which('ffmpeg')),'ffprobe':bool(shutil.which('ffprobe')),
              'mcp_sdk':importlib.util.find_spec('mcp') is not None,
              'custom_brand':(HOME/'brand.json').is_file()}
    if checks['ffmpeg']:
        def supports(option,name):
            return name in subprocess.check_output(['ffmpeg','-hide_banner',option],text=True,timeout=10)
        checks.update(h264=supports('-encoders','libx264'),captions=supports('-filters','drawtext'))
    if os.getenv('PILOT_MODE')=='live':
        checks.update(boto3=importlib.util.find_spec('boto3') is not None,
                      saved_login=(HOME/'data'/'instagram.session').is_file(),legacy_token=bool(os.getenv('IG_TOKEN')),
                      api_version_set=bool(os.getenv('IG_VERSION')),bucket_set=bool(os.getenv('S3_BUCKET')),
                      write_switch=os.getenv('IG_ENABLE_WRITES')=='YES')
    return checks
