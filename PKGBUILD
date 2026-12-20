# Maintainer: 23wl <23wl@users.noreply.github.com>
pkgname=java2horizon
pkgver=1.0.0
pkgrel=1
pkgdesc="Convert Minecraft Java mods into Horizon .hmod content mods"
arch=('any')
url="https://github.com/23wl/java2horizon"
license=('MIT')
depends=('python')
source=("$pkgname-$pkgver.tar.gz::$url/archive/v$pkgver.tar.gz")
sha256sums=('SKIP')

package() {
  cd "$srcdir/$pkgname-$pkgver"
  install -Dm755 java2horizon.py "$pkgdir/usr/bin/java2horizon"
}
