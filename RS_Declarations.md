# RUST SIGNATURE: Declarations

**Rust Signature: the Noamundi mine footprint and its iron-oxide absorption, from EO-1 Hyperion**

Sakshi D. Maske · ORCID [0009-0002-5683-5966](https://orcid.org/0009-0002-5683-5966)

Short case study, rebuilt October 2026 and revised December 2026 · Code: [github.com/sakshimaske303-commits/RUST_SIGNATURE](https://github.com/sakshimaske303-commits/RUST_SIGNATURE)

## In brief

- One EO-1 Hyperion scene (16 April 2011) over the Noamundi iron-ore mine, Jharkhand, analysed over 25.65 km² as apparent reflectance.
- 69% of the pixels in the three working areas listed by the Indian Bureau of Mines (inspection of 16 July 2024) are bare, against 21% in the rest of the area. Rectangles placed at random do as well in fewer than 1 draw in 250.
- Bare ground shows an absorption near 880 nm, where hematite and goethite absorb, and vegetation does not (median band depth 0.096 against 0.000).
- Within bare ground, and with NDVI held fixed, the working areas are no deeper than the rest, so at 30 m the map shows iron-bearing open ground, not individual pits.
- The mine's clearance already requires satellite mapping of the lease. This measure is a public, rerunnable check on the part of that record a satellite can see.
- At India's forest NPV rates for sal forest the 5.99 km² of bare ground in the window corresponds to Rs 57–96 crore, an order of magnitude rather than a figure for the lease.
- The December 2026 revision corrected the band wavelengths, replaced a scene-mean reference that made almost any bare pixel look iron-bearing, and corrected the forest class in the NPV range. The earlier headline numbers are withdrawn.

## What kind of work this is

This is a short methods case study, not a peer-reviewed paper or a preprint. It uses one date, 30 m pixels, no atmospheric correction and no field or laboratory spectra, so its class means "bare ground with an absorption near 880 nm" and is not a map of ore grade.

## Sources and reuse

The Hyperion scene is from the USGS EO-1 archive, accessed through Google Earth Engine (`EO1/HYPERION`). The three working areas are the latitude and longitude ranges in the Indian Bureau of Mines inspection report of 16 July 2024, so their rectangles are approximate and thirteen years later than the scene. The exported scene is in the repository, and `python run_all.py` reproduces every number in `outputs/summary.json` and `outputs/checks.json` and every figure and map.

## Author, funding and interests

I did the whole study alone: the question, the Earth Engine export, the processing, the classification, the check against the mine areas, the figures and the write-up. It received no funding, and I have no competing interests and no link with the mine's operator. Only public satellite imagery, a public government report and the operator's published compliance report are used, so no ethical approval was needed.

## AI assistance

I used Claude (Anthropic), an AI assistant, in a limited way on this case study. It helped me check that the areas, percentages and band depths quoted in the report and on the project page matched `outputs/summary.json`, and it helped me trace the cause when a processing or plotting script did not run. I wrote the original report myself, and asked it to point out sentences that were unclear or too technical, anything that seemed missing, and punctuation; I chose what to change. For the sections added in November 2026 (policy context, forest price and the indicator as a variable), it also helped me find and read the public sources, the mine's clearance compliance report and the 2022 NPV revision, and drafted text that I checked against those sources and edited. The choice of the scene, the band clean-up, the index definitions, the class rules and the reading of the results are my own. I checked everything it suggested and am responsible for the content.
