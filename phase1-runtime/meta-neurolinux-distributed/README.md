# meta-neurolinux-distributed

This layer provides recipes for the NeuroLinux distributed ecosystem components (Phase 4).

## Dependencies

This layer depends on:

* URI: git://git.yoctoproject.org/poky
  * branch: walnascar
  * revision: HEAD
* URI: git://git.openembedded.org/meta-openembedded
  * layers: meta-oe, meta-python, meta-networking
  * branch: walnascar
  * revision: HEAD
* URI: git://git.yoctoproject.org/meta-rust
  * branch: walnascar
  * revision: HEAD

## Components

### NeuroGrid

Distributed communication system for NeuroLinux with mesh networking, consensus algorithms, and DHT.

* **Recipe**: `recipes-neurogrid/neurogrid/neurogrid_0.1.0.bb`
* **Service**: `neurogrid.service`
* **Configuration**: `/etc/neurogrid/default.toml`

### NeuroHub

Cloud controller for managing distributed NeuroLinux systems.

* **Recipe**: `recipes-neurohub/neurohub/neurohub_0.1.0.bb`
* **Service**: `neurohub.service`
* **Configuration**: `/etc/neurohub/default.ini`

### NeuroForge SDK

Software Development Kit for building custom agents and applications for NeuroLinux.

* **Recipe**: `recipes-neuroforge/neuroforge-sdk/neuroforge-sdk_0.1.0.bb`
* **Tools**: `/usr/bin/neuroforge`
* **Templates**: `/usr/share/neuroforge-sdk/templates/`

### NeuroStore

Package registry and marketplace for NeuroLinux agents and applications.

* **Recipe**: `recipes-neurostore/neurostore/neurostore_0.1.0.bb`
* **Service**: `neurostore.service`
* **Configuration**: `/etc/neurostore/default.ini`

## Images

* **neurolinux-distributed-image.bb**: Complete NeuroLinux image with all distributed components

## Usage

To include this layer in your build, add it to your `bblayers.conf`:

```
BBLAYERS += "${LAYERDIR}/meta-neurolinux-distributed"
```

To build the complete NeuroLinux distributed image:

```
bitbake neurolinux-distributed-image
```

## Maintainer

* Diego Torres <diego.torres@organicaai.com>
