// =============================================================================
// Part2_QuPath_Fig2.groovy  (written by Part1_Panels_code.py)
// Purpose : Positive cell detection in the analysis regions of TRPM4 Fig2
// Usage   : run by Part2_QuPath_run.ps1 through the QuPath console
// Outputs : Part2_QuPath_Fig2_cells.tsv, _panels.tsv, _cells_qupath.tsv
// =============================================================================
import qupath.lib.objects.PathObjects
import qupath.lib.roi.ROIs
import qupath.lib.regions.ImagePlane
import qupath.lib.regions.RegionRequest
import qupath.lib.analysis.algorithms.EstimateStainVectors

def OUT_DIR = "C:/Users/Wong/Desktop/UK_applications_Dec2026/Imperial_3/QuPath_TRPM4_IHC/Part2_QuPath"
def TAG = "Fig2"
def MIN_CELLS = 30

def server = getCurrentImageData().getServer()
if (server.getWidth() != 2177 || server.getHeight() != 1683)
    throw new RuntimeException("FAIL GR-P2-01: image is " + server.getWidth() + " x " +
                               server.getHeight() + "; expected 2177 x 1683")
println "[PASS] GR-P2-01: image size 2177 x 1683"

setImageType('BRIGHTFIELD_H_DAB')
setColorDeconvolutionStains('{"Name" : "H-DAB default", "Stain 1" : "Hematoxylin", "Values 1" : "0.65111 0.70119 0.29049", "Stain 2" : "DAB", "Values 2" : "0.26917 0.56824 0.77759", "Background" : " 255 255 255"}')
setPixelSizeMicrons(0.59055, 0.59055)
removeAllObjects()

// stain vectors and background estimated on the positive-control panel
def EST = ["Fig2B", 1100, 8, 1068, 754]
def img = server.readRegion(RegionRequest.createInstance(server.getPath(), 1.0,
                            EST[1] as int, EST[2] as int, EST[3] as int, EST[4] as int))
def rgb = img.getRGB(0, 0, img.getWidth(), img.getHeight(), null, 0, img.getWidth())
def bright = (0..2).collect { ch -> def v = rgb.collect { (it >> (16 - 8 * ch)) & 0xff }.sort()
                                     v[(int) Math.floor(0.999 * (v.size() - 1))] }
if (bright.any { it < 240 })
    throw new RuntimeException("FAIL GR-P2-07: brightest pixels " + bright + " are not near white")
def bg = [255, 255, 255]
def s0 = getCurrentImageData().getColorDeconvolutionStains()
def st = EstimateStainVectors.estimateStains(img, s0, 0.05, 1.0, 1.0, true)
def angle = { a, b -> Math.toDegrees(Math.acos(Math.min(1.0d, (0..2).sum { a[it] * b[it] } as double))) }
def rows = []
for (k in [1, 2]) {
    def v = st.getStain(k).getArray()
    def v0 = s0.getStain(k).getArray()
    def ang = angle(v, v0)
    rows << [st.getStain(k).getName(), v[0], v[1], v[2], ang]
    if (ang > 30)
        throw new RuntimeException("FAIL GR-P2-07: " + st.getStain(k).getName() +
                                   " vector is " + String.format("%.1f", ang) + " degrees from the default")
}
getCurrentImageData().setColorDeconvolutionStains(st)
new File(OUT_DIR + "/Part2_QuPath_" + TAG + "_stains.tsv").withWriter("UTF-8") { w ->
    w.println("stain\tr\tg\tb\tdegrees_from_default\testimated_on\tbackground_rgb\tbrightest_rgb_p99.9")
    for (r in rows) w.println((r + [EST[0], bg.join(" "), bright.join(" ")]).join("\t"))
}
println "[PASS] GR-P2-07: stain vectors estimated on " + EST[0] + " (brightest pixels " + bright.join(" ") + "; " +
        rows.collect { it[0] + " " + String.format("%.1f", it[4]) + " deg from default" }.join(", ") + ")"

def plane = ImagePlane.getDefaultPlane()
def regions = [
    ["Fig2B", [1211.2, 2168.0, 2168.0, 1100.0, 1100.0, 1211.2], [8.0, 8.0, 762.6, 762.6, 90.2, 90.2]],
    ["Fig2C", [119.1, 1075.0, 1075.0, 8.0, 8.0, 119.1], [872.0, 872.0, 1624.7, 1624.7, 954.0, 954.0]],
    ["Fig2D", [1211.2, 2168.0, 2168.0, 1100.0, 1100.0, 1211.2], [872.0, 872.0, 1624.7, 1624.7, 954.0, 954.0]]
]
for (r in regions) {
    def roi = ROIs.createPolygonROI(r[1] as double[], r[2] as double[], plane)
    def ann = PathObjects.createAnnotationObject(roi)
    ann.setName(r[0])
    addObject(ann)
}
println "[PASS] GR-P2-02: " + regions.size() + " regions added"

selectAnnotations()
runPlugin('qupath.imagej.detect.cells.PositiveCellDetection', '{"detectionImageBrightfield": "Hematoxylin OD", "requestedPixelSizeMicrons": 0.6, "backgroundRadiusMicrons": 8.0, "backgroundByReconstruction": true, "medianRadiusMicrons": 0.0, "sigmaMicrons": 1.5, "minAreaMicrons": 10.0, "maxAreaMicrons": 400.0, "threshold": 0.1, "maxBackground": 2.0, "watershedPostProcess": true, "excludeDAB": false, "cellExpansionMicrons": 5.0, "includeNuclei": true, "smoothBoundaries": true, "makeMeasurements": true, "thresholdCompartment": "Cell: DAB OD mean", "thresholdPositive1": 0.2, "thresholdPositive2": 0.4, "thresholdPositive3": 0.6, "singleThreshold": false}')

def cells = getCellObjects() as List
def measure = { ml, k -> try { ml.get(k) } catch (MissingMethodException e) { ml.getMeasurementValue(k) } }
def failed = []
for (r in regions) {
    def n = cells.count { it.getParent()?.getName() == r[0] }
    println "  " + r[0] + ": " + n + " cells"
    if (n < MIN_CELLS) failed << r[0]
}
if (failed)
    throw new RuntimeException("FAIL GR-P2-03: fewer than " + MIN_CELLS + " cells in " + failed.join(", "))
println "[PASS] GR-P2-03: at least " + MIN_CELLS + " cells in every region (" + cells.size() + " in total)"

def keys = ["Cell: DAB OD mean", "Nucleus: DAB OD mean", "Cytoplasm: DAB OD mean",
            "Nucleus: Hematoxylin OD mean"]
def missing = keys.findAll { k -> Double.isNaN(measure(cells[0].getMeasurementList(), k)) }
if (missing) {
    def ml0 = cells[0].getMeasurementList()
    def names = { try { ml0.getNames() } catch (MissingMethodException e) { ml0.getMeasurementNames() } }
    println "Available measurements: " + names()
    throw new RuntimeException("FAIL GR-P2-04: measurements missing: " + missing.join(", "))
}
println "[PASS] GR-P2-04: DAB and haematoxylin measurements present"

new File(OUT_DIR + "/Part2_QuPath_" + TAG + "_cells.tsv").withWriter("UTF-8") { w ->
    w.println("name\tcentroid_x_px\tcentroid_y_px\tnucleus_area_px\tcell_dab_od_mean\t" +
              "nucleus_dab_od_mean\tcytoplasm_dab_od_mean\tnucleus_haem_od_mean\tqupath_class")
    for (c in cells) {
        def ml = c.getMeasurementList()
        def nroi = c.getNucleusROI()
        def croi = nroi ?: c.getROI()
        w.println([c.getParent()?.getName(), croi.getCentroidX(), croi.getCentroidY(),
                   nroi == null ? "" : nroi.getArea(),
                   measure(ml, keys[0]), measure(ml, keys[1]), measure(ml, keys[2]),
                   measure(ml, keys[3]),
                   c.getPathClass() == null ? "" : c.getPathClass().toString()].join("\t"))
    }
}
saveAnnotationMeasurements(OUT_DIR + "/Part2_QuPath_" + TAG + "_panels.tsv")
saveDetectionMeasurements(OUT_DIR + "/Part2_QuPath_" + TAG + "_cells_qupath.tsv")
println "[PASS] GR-P2-05: tables written to " + OUT_DIR
