from setuptools import find_namespace_packages, find_packages, setup

NAME = 'VideoLingo'
VERSION = '3.0.0'

with open('requirements.txt', encoding='utf-8') as f:
    requirements = f.read().splitlines()

setup(
    name=NAME,
    version=VERSION,
    packages=find_packages(include=['core', 'core.*'])
    + find_namespace_packages(include=['translations', 'translations.*']),
    package_data={'translations': ['*.json', 'README*.md']},
    install_requires=requirements
)
