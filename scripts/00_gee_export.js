// Rust Signature: export the 16 Apr 2011 Hyperion scene around the Noamundi workings (Earth Engine Code Editor)
var mine = ee.Geometry.Point([85.4955, 22.133]);
var aoi = mine.buffer(3000);
Map.centerObject(mine, 13);
Map.addLayer(aoi, {color: 'yellow'}, 'AOI (3 km)');

var all = ee.ImageCollection('EO1/HYPERION').filterBounds(aoi);
print('Hyperion scenes over the mine:', all.size());
print('Dates:', all.aggregate_array('system:time_start').map(function (t) { return ee.Date(t).format('YYYY-MM-dd'); }));

var img = ee.Image(all.filterDate('2011-04-16', '2011-04-17').first());
print('16 Apr 2011 scene:', img);
print('Scene footprint covers the whole AOI:', img.geometry().contains(aoi, 1));
Map.addLayer(img.select(['B029', 'B020', 'B012']), {min: 0, max: 4000}, 'Hyperion 16 Apr 2011 (true colour)');

Export.image.toDrive({
  image: img.clip(aoi),
  description: 'Noamundi_Hyperion_16Apr2011_mine',
  folder: 'RUST_SIGNATURE',
  region: aoi,
  scale: 30,
  crs: 'EPSG:32645',
  maxPixels: 1e9
});
