"""Setup configuration for video-downloader package."""

from setuptools import setup, find_packages
import os

# Read README for long description
def read_readme():
    readme_path = os.path.join(os.path.dirname(__file__), "README.md")
    if os.path.exists(readme_path):
        with open(readme_path, encoding="utf-8") as f:
            return f.read()
    return "Video Downloader - Web crawling and video downloading tool"

# Read version from package
def read_version():
    version_file = os.path.join("src", "video_downloader", "__init__.py")
    with open(version_file, encoding="utf-8") as f:
        for line in f:
            if line.startswith("__version__"):
                return line.split("=")[1].strip().strip('"').strip("'")
    return "0.1.0"

setup(
    name="video-downloader",
    version=read_version(),
    author="Video Downloader Team",
    author_email="team@example.com",
    description="A tool for crawling websites and downloading discovered videos",
    long_description=read_readme(),
    long_description_content_type="text/markdown",
    url="https://github.com/example/video-downloader",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Internet :: WWW/HTTP :: Indexing/Search",
        "Topic :: Multimedia :: Video",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.9",
    install_requires=[
        "crawlee[playwright]>=0.1.0",
        "yt-dlp>=2023.10.0",
        "aiofiles>=23.0.0",
        "tqdm>=4.65.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-asyncio>=0.21.0",
            "black>=23.0.0",
            "mypy>=1.5.0",
            "pylint>=2.17.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "video-downloader=video_downloader.cli:main",
        ],
    },
    include_package_data=True,
    zip_safe=False,
)