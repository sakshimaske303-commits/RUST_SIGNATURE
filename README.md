# Rust Signature: the Noamundi mine footprint and its iron-oxide absorption, from EO-1 Hyperion

A short case study. I took one EO-1 Hyperion scene (16 April 2011) over the Noamundi iron-ore mine in Jharkhand, India, and asked one question. Does a single public hyperspectral scene show the mine's open ground, and an iron-oxide absorption on it, where the regulator's own record places the workings? An earlier Hyperion study of Noamundi graded the ore (Magendran & Sanjeevi, 2014). This one asks something a monitoring condition needs instead, a measure anyone can rerun and lay over the official record. Two short sections then ask what such a check can do for a regulator, and what the open ground is worth at the state's own forest price.

The study was revised in December 2026 after a review. The section "What I changed in December 2026" lists every change and the numbers that are withdrawn.

![poster](outputs/rust_signature_poster.png)

## What I did

1. **Data.** Hyperion scene (Pearlman et al., 2003) of 16 April 2011 from Google Earth Engine (`EO1/HYPERION`, Gorelick et al., 2017), clipped to a 3 km radius around the workings (`scripts/00_gee_export.js`). The scene edge cuts off the eastern part of the circle, so 25.65 km² is analysed.
2. **Radiance.** Earth Engine stores Hyperion as scaled integers, so I divide by 40 (VNIR, B008–B057) and by 80 (SWIR, B077–B224) to get radiance. Each band gets its centre wavelength and width from the Earth Engine catalogue (`scripts/hyperion_bands.csv`).
3. **Band clean-up.** I drop the water-vapour and CO₂ bands (1115–1145, 1340–1470, 1790–1970, 1995–2020 nm), the SWIR bands that repeat the end of the VNIR range, and bands that are empty or drop out. 157 of 198 bands remain.
4. **Apparent reflectance.** I divide each band's radiance by the sun's irradiance in that band (ASTM G173-03 extraterrestrial spectrum, averaged over the band's width). This takes the shape of the solar spectrum out of every pixel. The sun angle and the Earth–Sun distance change all bands by the same factor, so they cancel in every ratio I use. No atmospheric correction is applied, so the oxygen band at 762 nm and the water-vapour bands near 820 and 940 nm stay in the spectra.
5. **Joining the two detectors.** VNIR and SWIR come from two detectors, and in this scene the SWIR reads about 6% higher where they overlap. I bring SWIR onto VNIR pixel by pixel, using the overlap at 912–925 nm.
6. **Indices.**
   - NDVI from red (640–680 nm) and NIR (820–880 nm) apparent reflectance.
   - Band depth near 880 nm (Clark & Roush, 1984), calculated as 1 − centre / continuum. The centre is 860–900 nm, where hematite and goethite absorb because of ferric iron (Hunt, 1977). The straight-line continuum runs between 738–756 nm and 988–1028 nm. These windows are my own choice. They keep the left shoulder below the oxygen band and the right shoulder past the strongest part of the 940 nm water band.
7. **Classes.**
   - Vegetation, where NDVI is above an Otsu threshold (Otsu, 1979), here 0.195.
   - Bare ground with ferric-type absorption, where the band depth is deeper than in 95% of vegetation pixels (0.097). Vegetation cannot carry this feature, so it sets the noise.
   - Bare ground without clear absorption, which is the rest.
8. **Check against the mine.** I compare the classes with the three working areas in the Indian Bureau of Mines inspection report of 16 July 2024 (Hill 3&4, Hill 5&6 and the Western Pit). The report gives each area as a range of latitude and longitude, and I use its "Proposals" column. Then I drop the same three rectangles at random 5,000 times inside the scene, to see how often chance alone does as well.

I run the whole analysis with one command, `python run_all.py`, on the exported tif in this folder.

## Results

| | |
|---|---|
| Area analysed | 25.65 km² |
| Vegetation | 19.66 km² |
| Bare ground | 5.99 km² |
| of which with ferric-type absorption | 2.98 km² |
| of which without clear absorption | 3.01 km² |
| Median band depth, vegetation / bare ground | 0.000 / 0.096 |
| Bare ground, inside the working areas / rest of the area | 69% / 21% |
| Same, with the rectangles placed at random 5,000 times | mean 27%, 95th percentile 53%, p = 0.003 |
| Bare ground with ferric-type absorption, inside / rest | 43% / 10% (random placement p = 0.007) |
| Share of bare ground with the absorption, inside / rest | 62% / 48% |
| Inside vs rest, within bare ground, NDVI held fixed | no deeper (−0.008) |

- **The open ground sits where the record puts the workings.** 69% of the pixels in the three listed working areas are bare, against 21% in the rest of the window. Rectangles of the same size placed at random reach that share in fewer than 1 draw in 250. Hill 3&4 and Hill 5&6 are 76% and 78% bare. The Western Pit is 46% bare, with forest still inside its rectangle in 2011.
- **Bare ground shows a dip near 880 nm and vegetation does not.** The median band depth is 0.096 on bare ground and 0.000 on vegetation. The dip sits where hematite and goethite absorb. Without field spectra or atmospheric correction this is consistent with ferric iron but does not prove it.
- **Inside bare ground, the working areas are not deeper.** The share of bare ground with the absorption is higher inside the rectangles (62% against 48%), but the band depth falls as NDVI rises, and the working areas are barer. Once NDVI is held fixed, working-area bare ground is no deeper than other bare ground (−0.008). At 30 m the map shows iron-bearing open ground, not individual pits.
- **The record is from 2024 and the scene from 2011.** Most of the ground the 2024 report lists for development was already open in 2011. The Western Pit is the exception, which fits a pit that grew after 2011.

### How robust it is

`outputs/sensitivity.csv` reruns the main numbers under each choice. The pattern holds in every case. Working areas are barer than the rest (62–80% against 13–45%), and with NDVI held fixed they are never deeper (−0.002 to −0.009). Areas move more. Bare ground ranges from 3.89 to 11.93 km² as the NDVI threshold moves from 0.15 to 0.25, and the area with the absorption from 1.62 to 4.59 km² across the band-depth threshold and the detector join. Using the report's "Actual work" ranges instead of "Proposals" gives 62% bare inside against 22% outside.

## Limits

- One date (2011), 30 m pixels, no field or lab spectra. The class is "bare ground with an absorption near 880 nm", not an ore-grade map. Grading the ore needs field samples and spectral unmixing, as in Magendran & Sanjeevi (2014).
- No atmospheric correction. The windows avoid the strongest oxygen and water bands, and vegetation, which sees the same atmosphere, shows no dip. But a correction with a radiative-transfer model, or a scene from a newer sensor such as EnMAP, would be the stronger test.
- Detector stripes are still visible in the band-depth map. An earlier column-by-column destriping did not suit this map-projected grid, where the stripes run at a slight angle, so it is no longer used. With it, the results barely change (`outputs/sensitivity.csv`).
- The vegetation mask has not been checked against high-resolution imagery from 2010–2012. That check would give it an accuracy figure.
- The working areas are rectangles from the ranges in a 2024 report, thirteen years after the scene.
- Hyperion's SWIR signal is noisy (Pearlman et al., 2003), so I do not use the 2200 nm clay feature.

## What I changed in December 2026

A review found four problems in the earlier version, and I rebuilt the study.

- **Wavelengths.** The code gave the VNIR bands wavelengths from a formula that was up to 9 nm off. Every band now takes its centre from the Earth Engine catalogue.
- **The reference spectrum.** The earlier version divided each pixel by the scene mean (IARR). This scene is about three-quarters forest, so a forest spectrum sat in the denominator, and almost any non-vegetated pixel then showed a "dip". 86.5% of bare ground passed the old test. The study now uses apparent reflectance, which needs no scene mean, and sets the threshold from vegetation.
- **Destriping.** Dropped from the main result, as above.
- **The working areas.** They now cite the inspection report and its date (16 July 2024), and the comparison with random placement is new.

Withdrawn numbers. 68% against 23% iron-oxide pixels, 6.42 km² of iron-oxide ground, the median depths 0.048 and 0.049, r = −0.80, and the forest-price range of ₹49–117 crore. The forest-price range also used the wrong forest class (next section).

## Policy context: a monitoring condition

- **The clearance asks for this measurement.** The mine's environmental clearance of 10 June 2013 (J-11015/104/2011-IA.II(M), specific condition 33) requires "digital processing of the entire lease area using remote sensing technique" once in three years. The clearance of 6 September 2021 asks for a land use and land cover map of the lease once in five years. The operator has to prepare these maps. In its compliance report for October 2025 to March 2026, the reply names the private agency that makes them and encloses the map as an annexure. The reply itself gives no imagery date or resolution.
- **A record the regulated firm produces.** The lease covers 1,160.06 ha, of which 762.42 ha is forest land (same report). The map that shows whether this land is worked and reclaimed as approved is prepared by the operator and reported in its own compliance report. That is self-reported compliance, and the regulator has to verify what the firm reports.
- **What a public check adds.** Free archive imagery, code anyone can rerun, and a benchmark taken from the regulator's own inspection report. This study shows that such a check can confirm where the ground is open, beyond what chance placement gives. At 30 m it cannot say which pit is active, or whether a dump has been reclaimed to the standard the closure plan sets.
- **An early baseline.** The scene is from April 2011, two years before the 2013 clearance. The same measure on a recent image would turn a footprint into a change, which is what a monitoring condition is meant to track.

## The open ground at the state's own forest price

India charges a one-off Net Present Value (NPV) for each hectare of forest land diverted to non-forest use, paid into the compensatory afforestation fund. The rates depend on the forest's eco-class and canopy density (Supreme Court of India, 2008). Sal forest is tropical moist deciduous forest, eco-class I, or, where drier, tropical dry deciduous forest, eco-class III (Central Empowered Committee, n.d.). Applied to the measured bare ground, the schedule gives an order of magnitude, not a bill.

| NPV rate used | Rs lakh per ha | 5.99 km² (599 ha), Rs crore |
|---|---|---|
| Lowest for sal: eco-class III, open forest | 9.58 | 57.4 |
| Highest: eco-class I, very dense forest | 15.96 | 95.6 |

Rates after the revision reported in January 2022, which raised the 2008 schedule by a factor of 1.53.

- **What the number is.** A national schedule set by forest class and canopy density. It is a transferred value. A hectare of sal forest in West Singhbhum is charged the same as any other hectare of that class and density, whatever the people around it use it for.
- **What it is not.** A figure for this lease. The 3 km window is not the lease boundary, which is not public as a map, and part of the bare ground was diverted long before 2011 or was never forest.
- **The quantity is as uncertain as the price.** The bare area moves from 389 to 1,193 ha as the NDVI threshold moves from 0.15 to 0.25, so the same rates give anything from ₹37 crore to ₹190 crore. A validated vegetation mask would narrow the quantity. A site-specific value, such as a choice experiment with the households that use the forest, would be needed for the price.

## Reading the indicator as a variable

If the open-ground class were used as a regressor, for example mining disturbance in a study of forest livelihoods, the structure of its error would matter more than its accuracy.

- **The error is not classical.** A misclassified 0/1 indicator cannot have an error independent of the truth. A disturbed pixel can only be missed, and an undisturbed one can only be falsely flagged (Aigner, 1973). Here the error also moves with vegetation cover. Within bare ground, band depth and NDVI correlate at r = −0.58.
- **The 21% outside the boxes is not a false-positive rate.** Much of the ground outside the three boxes is real mine ground that the inspection report does not list, so the benchmark measures agreement, not error.
- **So the bias has no safe direction.** Classical error pulls an estimate toward zero. If the error is tied to vegetation, and vegetation also affects the outcome being studied, the bias can go either way.
- **What would fix it.** A validation sample with known status, such as surveyed workings or labelled high-resolution imagery, to estimate the misclassification rates and correct for them. Jain (2020) makes the same point for satellite data in causal studies.

## Declarations

The short statement is in [`RS_Declarations.pdf`](RS_Declarations.pdf) (source: [`RS_Declarations.md`](RS_Declarations.md)):

- **Type of work:** a short methods case study, not a peer-reviewed paper or preprint.
- **Author, funding, interests:** single author; no funding; no competing interests and no link with the mine's operator.
- **Data:** public USGS EO-1 Hyperion imagery (via Google Earth Engine), the public Indian Bureau of Mines inspection report and the operator's published compliance report; no ethical approval needed.
- **AI assistance:** Claude (Anthropic) helped check the reported numbers against `outputs/summary.json`, trace script errors, and flag unclear wording and punctuation in my own text. For the November 2026 sections on policy context, forest price and the indicator as a variable, it also helped find the public sources and drafted text that I checked and edited. The analysis choices and interpretation are mine.

## Files

- `scripts/00_gee_export.js`: Earth Engine export
- `scripts/common.py`: settings shared by all scripts (working areas, windows, band table, helpers)
- `scripts/hyperion_bands.csv`: band centres and widths from the Earth Engine catalogue
- `scripts/01_prepare.py`: radiance, band clean-up, apparent reflectance, detector join, band QA plot
- `scripts/02_indices_and_classes.py`: NDVI, band depth, classes, working-area check, `outputs/summary.json`
- `scripts/04_checks.py`: random placement and sensitivity, `outputs/checks.json` and `outputs/sensitivity.csv`
- `scripts/03_figures_and_map.py`: maps, poster, interactive map (`outputs/noamundi_classification_map.html`) and plots

## References

- Aigner, D. J. (1973). Regression with a binary independent variable subject to errors of observation. *Journal of Econometrics*, 1(1), 49–59. [https://doi.org/10.1016/0304-4076(73)90005-5](https://doi.org/10.1016/0304-4076%2873%2990005-5)
- ASTM International. (2003). *ASTM G173-03, Standard tables for reference solar spectral irradiances: Direct normal and hemispherical on 37° tilted surface* (extraterrestrial column, via pvlib; Anderson et al., 2023).
- Anderson, K. S., Hansen, C. W., Holmgren, W. F., Jensen, A. R., Mikofski, M. A., & Driesse, A. (2023). pvlib python: 2023 project update. *Journal of Open Source Software*, 8(92), 5994. [https://doi.org/10.21105/joss.05994](https://doi.org/10.21105/joss.05994)
- Central Empowered Committee. (n.d.). *Supplementary report in I.A. No. 826 in I.A. No. 566 regarding calculation of Net Present Value payable on use of forest land of different types for non-forest purposes*. [forestsclearance.nic.in](https://forestsclearance.nic.in/writereaddata/CECReport/ReportofCEC.htm)
- Clark, R. N., & Roush, T. L. (1984). Reflectance spectroscopy: Quantitative analysis techniques for remote sensing applications. *Journal of Geophysical Research*, 89(B7), 6329–6340. [https://doi.org/10.1029/JB089iB07p06329](https://doi.org/10.1029/JB089iB07p06329)
- Gadallah, F. L., Csillag, F., & Smith, E. J. M. (2000). Destriping multisensor imagery with moment matching. *International Journal of Remote Sensing*, 21(12), 2505–2511. [https://doi.org/10.1080/01431160050030592](https://doi.org/10.1080/01431160050030592)
- Gorelick, N., Hancher, M., Dixon, M., Ilyushchenko, S., Thau, D., & Moore, R. (2017). Google Earth Engine: Planetary-scale geospatial analysis for everyone. *Remote Sensing of Environment*, 202, 18–27. [https://doi.org/10.1016/j.rse.2017.06.031](https://doi.org/10.1016/j.rse.2017.06.031)
- Hunt, G. R. (1977). Spectral signatures of particulate minerals in the visible and near infrared. *Geophysics*, 42(3), 501–513. [https://doi.org/10.1190/1.1440721](https://doi.org/10.1190/1.1440721)
- Indian Bureau of Mines. (2024). *MCDR inspection report, Noamundi Iron Mine (inspection of 16 July 2024)*. Ranchi Regional Office, file MCDR-MiFL0FE/1/2023-RCH-IBM_EZ. [ibm.gov.in (PDF)](https://ibm.gov.in/writereaddata/files/17337395706756c43276322Noamundi_Iron_Mine.pdf)
- Jain, M. (2020). The benefits and pitfalls of using satellite data for causal inference. *Review of Environmental Economics and Policy*, 14(1), 157–169. [https://doi.org/10.1093/reep/rez023](https://doi.org/10.1093/reep/rez023)
- Kruse, F. A. (1988). Use of airborne imaging spectrometer data to map minerals associated with hydrothermally altered rocks in the northern Grapevine Mountains, Nevada and California. *Remote Sensing of Environment*, 24(1), 31–51. [https://doi.org/10.1016/0034-4257(88)90004-1](https://doi.org/10.1016/0034-4257%2888%2990004-1)
- Magendran, T., & Sanjeevi, S. (2014). Hyperion image analysis and linear spectral unmixing to evaluate the grades of iron ores in parts of Noamundi, Eastern India. *International Journal of Applied Earth Observation and Geoinformation*, 26, 413–426. [https://doi.org/10.1016/j.jag.2013.09.004](https://doi.org/10.1016/j.jag.2013.09.004)
- MoEF&CC effects upward revision in NPV, with certain exemptions. (2022, January 21). *The Hitavada*. [thehitavada.com](https://www.thehitavada.com/Encyc/2022/1/21/MoEF-CC-effects-upward-revision-in-NPV-with-certain-exemptions.html)
- Otsu, N. (1979). A threshold selection method from gray-level histograms. *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62–66. [https://doi.org/10.1109/TSMC.1979.4310076](https://doi.org/10.1109/TSMC.1979.4310076)
- Pearlman, J. S., Barry, P. S., Segal, C. C., Shepanski, J., Beiso, D., & Carman, S. L. (2003). Hyperion, a space-based imaging spectrometer. *IEEE Transactions on Geoscience and Remote Sensing*, 41(6), 1160–1173. [https://doi.org/10.1109/TGRS.2003.815018](https://doi.org/10.1109/TGRS.2003.815018)
- Supreme Court of India. (2008). *T.N. Godavarman Thirumulpad v. Union of India*, order of 28 March 2008 fixing NPV rates by eco-value class. [indiankanoon.org](https://future.indiankanoon.org/doc/883092/)
- Tata Steel. (2026). *Half-yearly environmental clearance compliance report, Noamundi Iron Mine, October 2025 to March 2026*. [tatasteel.com (PDF)](https://www.tatasteel.com/media/25891/nim-ec-compliance-oct25-to-mar26.pdf)
