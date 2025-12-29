#!/bin/sh
# INFO.sh
. /pkgscripts/include/pkg_util.sh

package="dinodone"
version="0.1.0-0001"
os_min_ver="7.0-40000"
displayname="Dino Done"
description="Calm, memory-first household chore board."
arch="noarch"
maintainer="Dino Done"
startable="yes"
install_dep_packages="python313"

pkg_dump_info
