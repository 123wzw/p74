from setuptools import setup, find_packages

setup(
    name='synbio-cli',
    version='1.0.0',
    description='Synthetic Biology Command Line Tool',
    packages=find_packages(),
    install_requires=[
        'click>=8.1.0',
        'rich>=13.0.0',
        'biopython>=1.80',
        'requests>=2.28.0',
    ],
    entry_points={
        'console_scripts': [
            'synbio-cli=synbio_cli.cli:main',
        ],
    },
    python_requires='>=3.9',
)
