from setuptools import setup, find_packages

setup(
    name="evernote-assistant",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "evernote3",
        "requests",
        "typer[all]",
        "fastapi",
        "uvicorn",
        "python-dotenv",
    ],
    entry_points={
        "console_scripts": [
            "enote=cli.app:app",
        ],
    },
)
