# ECEDiTS Setup Guide

## Fabric SDK Setup

```bash
cd transactions/fabric-py/fabric-sdk-py
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .
mkdir fabric-bin
curl -L https://github.com/hyperledger/fabric/releases/download/v1.4.6/hyperledger-fabric-linux-amd64-1.4.6.tar.gz | tar -C fabric-bin -vxz
```

## GPU Setup (Linux)

The installation of nvidia Container Toolkit is needed.
Visit the site: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html

After installation:
```bash
sudo systemctl restart docker
sudo systemctl status docker
```

And you are all set.
