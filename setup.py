from setuptools import setup
from setuptools.command.build_py import build_py
from pathlib import Path
import shutil

class Build(build_py):
    def run(self):
        super().run()
        for path in [Path("brand.example.json"), *Path("skills").glob("*/SKILL.md"),
                     Path("assets/study0.mp4"),Path("assets/study1.mp4")]:
            dest = Path(self.build_lib)/"pilot"/"resources"/path
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,dest)

setup(cmdclass={"build_py":Build})
