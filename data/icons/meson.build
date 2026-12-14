application_id = 'io.github.actionschnitzel.actiongroovenc'

scalable_dir = 'hicolor' / 'scalable' / 'apps'
symbolic_dir = 'hicolor' / 'symbolic' / 'apps'
install_data(
  scalable_dir / ('@0@.svg').format(application_id),
  install_dir: get_option('datadir') / 'icons' / scalable_dir
)
install_data(
  scalable_dir / 'checkmark.svg',
  install_dir: get_option('datadir') / 'icons' / scalable_dir
)
install_data(
  scalable_dir / 'share-alt-symbolic.svg',
  scalable_dir / 'cross-small-symbolic.svg',
  install_dir: get_option('datadir') / 'icons' / symbolic_dir
)
install_data(
  scalable_dir / 'double-ended-arrows-vertical.svg',
  rename: 'double-ended-arrows-vertical-symbolic.svg',
  install_dir: get_option('datadir') / 'icons' / symbolic_dir
)
install_data(
  scalable_dir / 'playlist-shuffle.svg',
  rename: 'playlist-shuffle-symbolic.svg',
  install_dir: get_option('datadir') / 'icons' / symbolic_dir
)
install_data(
  scalable_dir / 'playlist-consecutive.svg',
  rename: 'playlist-consecutive-symbolic.svg',
  install_dir: get_option('datadir') / 'icons' / symbolic_dir
)

install_data(
  symbolic_dir / ('@0@-symbolic.svg').format(application_id),
  install_dir: get_option('datadir') / 'icons' / symbolic_dir
)