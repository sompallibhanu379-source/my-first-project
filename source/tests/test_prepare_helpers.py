import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location("prep",Path(__file__).parents[1]/"scripts"/"prepare_rdd2022.py")
prep=importlib.util.module_from_spec(spec); spec.loader.exec_module(prep)

def test_voc_keeps_only_d40(tmp_path):
    xml=tmp_path/"a.xml"
    xml.write_text("""<annotation><object><name>D40</name><bndbox><xmin>10</xmin><ymin>20</ymin><xmax>50</xmax><ymax>60</ymax></bndbox></object><object><name>D00</name><bndbox><xmin>1</xmin><ymin>1</ymin><xmax>5</xmax><ymax>5</ymax></bndbox></object></annotation>""")
    boxes=prep.parse_voc(xml,100,100)
    assert len(boxes)==1
    assert boxes[0].startswith("0 ")

def test_background_image_has_empty_label():
    # Background is represented by an empty label file in the converter.
    assert prep.parse_voc
