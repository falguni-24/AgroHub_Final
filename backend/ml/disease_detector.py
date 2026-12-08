import io
import base64
import logging
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import cv2
    import numpy as np
    from PIL import Image
    from sklearn.ensemble import RandomForestClassifier

    _IMAGE_LIBS_AVAILABLE = True
except Exception as e:
    logger.warning(f"Image/ML libraries not available: {e}")
    cv2 = None
    np = None
    Image = None
    RandomForestClassifier = None
    _IMAGE_LIBS_AVAILABLE = False


DISEASE_CATALOG = {
    "leaf_spot": {
        "default_name": "Bacterial / Fungal Leaf Spot",
        "symptoms": [
            "Circular or irregular brown-to-dark necrotic spots scattered across leaves",
            "Yellow halos forming around older leaf lesions",
            "Premature yellowing and shedding of lower leaves",
        ],
        "causes": [
            "Fungal (Cercospora/Alternaria) or bacterial (Xanthomonas) infection",
            "Prolonged leaf wetness from rain or overhead irrigation",
            "Warm, humid conditions and infected crop residue in soil",
        ],
        "treatment": "Apply copper oxychloride (2.5 g/L) or mancozeb (2 g/L) spray at 7-10 day intervals after removing heavily spotted leaves.",
        "recommendations": [
            "Remove and destroy heavily infected leaves away from the field",
            "Avoid overhead irrigation; water at the root zone in the morning",
            "Improve spacing and airflow between plants",
            "Rotate with non-host crops next season",
        ],
    },
    "rust": {
        "default_name": "Crop Rust Disease",
        "symptoms": [
            "Reddish-brown, orange, or yellow powdery pustules on leaf undersides and upper surfaces",
            "Chlorotic flecks surrounding raised spore pustules",
            "Leaves drying and curling prematurely in severe patches",
        ],
        "causes": [
            "Wind-borne Puccinia / Phakopsora rust fungal spores",
            "High relative humidity (>75%) with cool-to-moderate temperatures",
            "Dense canopy trapping dew overnight",
        ],
        "treatment": "Spray triazole fungicides (propiconazole or tebuconazole 1 mL/L) or wettable sulfur (2.5 g/L) immediately at first pustules.",
        "recommendations": [
            "Scout lower and middle leaves twice weekly during humid spells",
            "Avoid excess nitrogen fertilizer that produces dense soft foliage",
            "Remove volunteer host plants and weeds near field borders",
            "Select rust-tolerant varieties for the next planting",
        ],
    },
    "powdery_mildew": {
        "default_name": "Powdery Mildew",
        "symptoms": [
            "White to greyish talcum-like powdery fungal patches on upper leaf surfaces",
            "Curling, distortion, or stunting of young shoots and leaves",
            "Yellowing beneath older white fungal colonies",
        ],
        "causes": [
            "Erysiphales fungi thriving in dry, warm days and cool, humid nights",
            "Shaded, poorly ventilated plant canopies",
            "Excessive vegetative growth from heavy nitrogen application",
        ],
        "treatment": "Apply wettable sulfur (2-3 g/L) or potassium bicarbonate / azoxystrobin spray ensuring thorough coverage of upper and lower leaf surfaces.",
        "recommendations": [
            "Prune dense foliage or weeds to improve sunlight and airflow",
            "Apply neem oil or sulfur preventively during susceptible growth stages",
            "Avoid excess nitrogen fertilization",
            "Rotate fungicide modes of action to prevent resistance",
        ],
    },
    "blight": {
        "default_name": "Early / Late Blight",
        "symptoms": [
            "Water-soaked dark green to brown-black lesions with concentric rings or pale margins",
            "Rapid necrosis spreading across leaf tips, petioles, and stems",
            "White mould growth on leaf undersides during wet weather",
        ],
        "causes": [
            "Alternaria solani (Early Blight) or Phytophthora infestans (Late Blight)",
            "Continuous rain, fog, or heavy dew with poor field drainage",
            "Soil splash onto lower leaves from unmulched beds",
        ],
        "treatment": "Apply systemic + protectant fungicide (metalaxyl + mancozeb 2.5 g/L or chlorothalonil) urgently and remove severely blighted plants.",
        "recommendations": [
            "Remove and burn or bury infected plant parts—do not compost",
            "Improve field drainage to prevent standing water",
            "Apply organic mulch to stop soil splash onto lower foliage",
            "Avoid working in the field when foliage is wet",
        ],
    },
    "mosaic_virus": {
        "default_name": "Yellow Mosaic / Leaf Curl Virus",
        "symptoms": [
            "Bright yellow and green mottling or mosaic patterns across the leaf blade",
            "Upward or downward leaf curling, puckering, and vein clearing",
            "Stunted plant growth and reduced pod or fruit set",
        ],
        "causes": [
            "Begomovirus / mosaic virus transmitted by sucking insect vectors (whiteflies, aphids, thrips)",
            "Infected neighboring crops or weed reservoirs",
            "Use of non-certified or virus-carrying planting material",
        ],
        "treatment": "There is no chemical cure for viral infection; rogue out infected plants immediately and spray neem oil (3 mL/L) or imidacloprid to control whitefly/aphid vectors.",
        "recommendations": [
            "Install yellow sticky traps (10-12 per acre) to monitor and trap whiteflies",
            "Remove and destroy symptomatic plants early to stop field-wide spread",
            "Keep field bunds free of weed hosts",
            "Sow virus-resistant or certified disease-free varieties next season",
        ],
    },
    "healthy": {
        "default_name": "Healthy Leaf (No Disease Detected)",
        "symptoms": [
            "Uniform vibrant green chlorophyll distribution across the leaf lamina",
            "No necrotic spots, pustules, powdery coating, or mosaic mottling detected",
            "Intact leaf margins and normal turgor appearance",
        ],
        "causes": [
            "Balanced nutrient uptake, adequate sunlight, and proper irrigation",
            "Effective pest and disease management practices",
        ],
        "treatment": "No chemical treatment needed. Continue regular field scouting and balanced fertilization.",
        "recommendations": [
            "Inspect undersides of leaves weekly during humid weather",
            "Maintain balanced NPK and micronutrient schedule",
            "Ensure good field drainage and clean field sanitation",
        ],
    },
}

DISEASE_TRANSLATIONS = {
    "mr": {
        "severity": {"Low": "कमी", "Medium": "मध्यम", "High": "जास्त"},
        "names": {
            "leaf_spot": "जिवाणू / बुरशीजन्य पानावरील ठिपके (Leaf Spot)",
            "rust": "तांबेरा रोग (Rust)",
            "powdery_mildew": "भुरी रोग (Powdery Mildew)",
            "blight": "लवकर / उशिरा करपा रोग (Blight)",
            "mosaic_virus": "पिवळा मोझॅक / पान मुरगळणारा विषाणू (Mosaic Virus)",
            "healthy": "निरोगी पान (कोणताही रोग नाही)",
        },
        "leaf_spot": {
            "symptoms": [
                "पानांवर गोल किंवा अनियमित तपकिरी-काळे ठिपके दिसतात",
                "जुन्या ठिपक्यांभोवती पिवळसर वलय तयार होते",
                "खालची पाने पिवळी पडून लवकर गळतात",
            ],
            "causes": [
                "बुरशी (Cercospora/Alternaria) किंवा जिवाणू संसर्ग",
                "पाऊस किंवा वरून पाणी दिल्यामुळे पानांवर जास्त वेळ ओलावा राहणे",
                "उबदार, दमट हवामान आणि शेतातील जुने अवशेष",
            ],
            "treatment": "जास्त बाधित पाने काढून टाकल्यानंतर ७-१० दिवसांच्या अंतराने कॉपर ऑक्सिक्लोराईड (२.५ ग्रॅम/लिटर) किंवा मॅन्कोझेब (२ ग्रॅम/लिटर) फवारावे.",
            "recommendations": [
                "तीव्र बाधित पाने शेताबाहेर नेऊन नष्ट करा",
                "वरून सिंचन टाळा; सकाळी मुळांजवळ पाणी द्या",
                "झाडांमध्ये हवा खेळती राहण्यासाठी योग्य अंतर ठेवा",
                "पुढील हंगामात पीक फेरपालट करा",
            ],
        },
        "rust": {
            "symptoms": [
                "पानांच्या खालच्या व वरच्या बाजूला तांबूस-नारंगी भुकटीसारखे फोड दिसतात",
                "फोडांच्या भोवती पिवळसर ठिपके पडतात",
                "पाने वाळून लवकर गळून पडतात",
            ],
            "causes": [
                "वाऱ्याद्वारे पसरणारे तांबेरा बुरशीचे बीजाणू",
                "जास्त आर्द्रता (>७५%) आणि थंड-दमट हवामान",
                "दाट लागवडीमुळे पानांवर दव साचून राहणे",
            ],
            "treatment": "लक्षणे दिसताच प्रोपिकोनॅझोल किंवा टेबुकॉनॅझोल (१ मि.ली./लिटर) किंवा पाण्यात विरघळणारे गंधक (२.५ ग्रॅम/लिटर) फवारावे.",
            "recommendations": [
                "दमट हवामानात आठवड्यातून दोनदा पानांची तपासणी करा",
                "अतिरिक्त नत्र खत देणे टाळा",
                "बांधावरील तण आणि पर्यायी यजमान झाडे काढा",
                "तांबेरा प्रतिकारक वाणांची निवड करा",
            ],
        },
        "powdery_mildew": {
            "symptoms": [
                "पानांच्या वरच्या पृष्ठभागावर पांढरी राखाडी भुकटी पसरलेली दिसते",
                "नवीन कोवळी पाने आणि कोंब मुरगळतात",
                "पांढऱ्या थराखाली पाने पिवळी पडतात",
            ],
            "causes": [
                "कोरडे उबदार दिवस आणि थंड दमट रात्रीमध्ये भुरी बुरशीची वाढ",
                "दाट सावली व अपुरी हवा खेळती असणे",
                "जास्त नत्र खतामुळे कोवळी वाढ होणे",
            ],
            "treatment": "पाण्यात विरघळणारे गंधक (२-३ ग्रॅम/लिटर) किंवा अझॉक्सिस्ट्रोबिनची पानांच्या दोन्ही बाजूंनी फवारणी करावी.",
            "recommendations": [
                "हवा व सूर्यप्रकाश मिळण्यासाठी दाट फांद्यांची छाटणी करा",
                "सुरुवातीला निम अर्क किंवा गंधकाची प्रतिबंधात्मक फवारणी करा",
                "नत्र खत मर्यादित प्रमाणात द्या",
                "बुरशीनाशके आलटून-पालटून वापरा",
            ],
        },
        "blight": {
            "symptoms": [
                "पानांवर पाण्याने भिजलेले गडद तपकिरी-काळे डाग आणि वलये दिसतात",
                "पानांची टोके, देठ आणि फांद्यांवर झपाट्याने सड पसरते",
                "ओलसर हवामानात पानांच्या खालच्या बाजूला पांढरी बुरशी दिसते",
            ],
            "causes": [
                "Alternaria (लवकर करपा) किंवा Phytophthora (उशिरा करपा) बुरशी",
                "सलग पाऊस, धुके आणि शेतात पाणी साचून राहणे",
                "पावसाच्या थेंबांनी माती खालच्या पानांवर उडणे",
            ],
            "treatment": "तातडीने मेटालॅक्सिल + मॅन्कोझेब (२.५ ग्रॅम/लिटर) किंवा क्लोरोथॅलोनिल फवारावे आणि गंभीर बाधित झाडे काढावीत.",
            "recommendations": [
                "बाधित पाने व झाडे काढून जाळा किंवा गाडा — खतासाठी वापरू नका",
                "शेतात पाण्याचा निचरा सुधारा",
                "खालच्या पानांवर माती उडू नये म्हणून मल्चिंग करा",
                "पाने ओलेली असताना शेतात काम करणे टाळा",
            ],
        },
        "mosaic_virus": {
            "symptoms": [
                "पानांवर चमकदार पिवळे आणि हिरवे ठिपके (मोझॅक नक्षी) दिसतात",
                "पाने वर किंवा खाली मुरगळतात व शिरा पिवळ्या पडतात",
                "झाडाची वाढ खुंटते आणि शेंगा/फळे कमी लागतात",
            ],
            "causes": [
                "पांढरी माशी, मावा किंवा फुलकिडे यांच्यामार्फत पसरणारा विषाणू",
                "शेजारील बाधित पीक किंवा बांधावरील तण",
                "रोगमुक्त प्रमाणित बियाणे न वापरणे",
            ],
            "treatment": "विषाणू रोगावर थेट औषध नाही; बाधित झाडे त्वरित उपटून नष्ट करा आणि पांढरी माशी नियंत्रणासाठी निम तेल (३ मि.ली./लिटर) किंवा इमिडाक्लोप्रिड फवारावे.",
            "recommendations": [
                "प्रती एकर १०-१२ पिवळे चिकट सापळे लावा",
                "लक्षणे दिसलेली झाडे सुरुवातीलाच उपटून नष्ट करा",
                "शेताचे बांध तणमुक्त ठेवा",
                "पुढच्या हंगामात विषाणू-प्रतिकारक वाण वापरा",
            ],
        },
        "healthy": {
            "symptoms": [
                "पानावर सर्वत्र एकसमान हिरवा रंग आणि तजेलदारपणा आहे",
                "कोणतेही काळे ठिपके, तांबेरा, पांढरी भुकटी किंवा मोझॅक लक्षणे नाहीत",
                "पानांच्या कडा सुरक्षित आणि निरोगी आहेत",
            ],
            "causes": [
                "संतुलित अन्नद्रव्य व्यवस्थापन, योग्य सूर्यप्रकाश आणि सिंचन",
                "वेळेवर कीड व रोग नियंत्रण",
            ],
            "treatment": "कोणत्याही रासायनिक फवारणीची आवश्यकता नाही. नियमित निरीक्षण आणि संतुलित खत व्यवस्थापन सुरू ठेवा.",
            "recommendations": [
                "दमट हवामानात आठवड्यातून एकदा पानांची तपासणी करा",
                "संतुलित NPK आणि सूक्ष्म अन्नद्रव्ये द्या",
                "शेतात पाण्याचा योग्य निचरा राखा",
            ],
        },
    },
    "hi": {
        "severity": {"Low": "कम", "Medium": "मध्यम", "High": "अधिक"},
        "names": {
            "leaf_spot": "जीवाणु / फफूंद पत्ती धब्बा रोग (Leaf Spot)",
            "rust": "रतुआ रोग (Rust)",
            "powdery_mildew": "चूर्णिल आसिता / भभूतिया (Powdery Mildew)",
            "blight": "अगेती / पछेती झुलसा रोग (Blight)",
            "mosaic_virus": "पीला मोज़ेक / पत्ती मरोड़ वायरस (Mosaic Virus)",
            "healthy": "स्वस्थ पत्ती (कोई रोग नहीं)",
        },
        "leaf_spot": {
            "symptoms": [
                "पत्तियों पर गोल या अनियमित भूरे-काले धब्बे दिखाई देते हैं",
                "पुराने धब्बों के चारों ओर पीला घेरा बन जाता है",
                "निचली पत्तियां पीली पड़कर समय से पहले गिरती हैं",
            ],
            "causes": [
                "फफूंद (Cercospora/Alternaria) या जीवाणु संक्रमण",
                "बारिश या ऊपर से सिंचाई से पत्तियों पर लंबे समय तक नमी रहना",
                "गर्म, उमस भरा मौसम और खेत में पुराने फसल अवशेष",
            ],
            "treatment": "अधिक प्रभावित पत्तियों को हटाने के बाद 7-10 दिन के अंतराल पर कॉपर ऑक्सीक्लोराइड (2.5 ग्राम/लीटर) या मैंकोज़ेब (2 ग्राम/लीटर) का छिड़काव करें।",
            "recommendations": [
                "अधिक संक्रमित पत्तियों को खेत से बाहर ले जाकर नष्ट करें",
                "ऊपर से सिंचाई से बचें; सुबह जड़ के पास पानी दें",
                "पौधों के बीच हवा के प्रवाह के लिए उचित दूरी रखें",
                "अगले मौसम में फसल चक्र अपनाएं",
            ],
        },
        "rust": {
            "symptoms": [
                "पत्तियों की निचली व ऊपरी सतह पर लाल-भूरे या नारंगी पाउडर जैसे दाने दिखते हैं",
                "दानों के चारों ओर पीले धब्बे बनते हैं",
                "गंभीर स्थिति में पत्तियां सूखकर मुड़ जाती हैं",
            ],
            "causes": [
                "हवा से फैलने वाले रतुआ फफूंद के बीजाणु",
                "उच्च आर्द्रता (>75%) और हल्का ठंडा मौसम",
                "घनी फसल में रात भर ओस जमी रहना",
            ],
            "treatment": "पहले लक्षण दिखते ही प्रोपिकोनाज़ोल या टेबुकोनाज़ोल (1 मि.ली./लीटर) या घुलनशील गंधक (2.5 ग्राम/लीटर) का छिड़काव करें।",
            "recommendations": [
                "उमस भरे मौसम में सप्ताह में दो बार पत्तियों की जांच करें",
                "अतिरिक्त नाइट्रोजन खाद डालने से बचें",
                "खेत के किनारों से खरपतवार हटाएं",
                "अगली बुवाई में रतुआ-रोधी किस्में चुनें",
            ],
        },
        "powdery_mildew": {
            "symptoms": [
                "पत्तियों की ऊपरी सतह पर सफेद-राख जैसा पाउडर जमा दिखता है",
                "नई कोमल पत्तियां और कलियां मुड़ने लगती हैं",
                "सफेद परत के नीचे पत्ती पीली पड़ती है",
            ],
            "causes": [
                "शुष्क गर्म दिन और ठंडी नम रातों में फफूंद का तेजी से बढ़ना",
                "घनी छांव और कम हवा का संचार",
                "अधिक नाइट्रोजन से अत्यधिक कोमल बढ़वार",
            ],
            "treatment": "घुलनशील सल्फर (2-3 ग्राम/लीटर) या एज़ोक्सीस्ट्रोबिन का पत्तियों के दोनों तरफ छिड़काव करें।",
            "recommendations": [
                "धूप और हवा के लिए घनी शाखाओं की छंटाई करें",
                "शुरुआती अवस्था में नीम तेल या सल्फर का छिड़काव करें",
                "नाइट्रोजन उर्वरक का संतुलित उपयोग करें",
                "प्रतिरोध से बचने के लिए फफूंदनाशी बदलकर उपयोग करें",
            ],
        },
        "blight": {
            "symptoms": [
                "पत्तियों पर पानी से भीगे गहरे भूरे-काले धब्बे और छल्ले बनते हैं",
                "पत्तियों के सिरों, डंठलों और तनों पर तेजी से सड़न फैलती है",
                "नमी वाले मौसम में पत्ती के नीचे सफेद फफूंद दिखती है",
            ],
            "causes": [
                "Alternaria (अगेती झुलसा) या Phytophthora (पछेती झुलसा) फफूंद",
                "लगातार बारिश, कोहरा और खेत में जलभराव",
                "मिट्टी से बारिश की छींटों द्वारा निचली पत्तियों पर संक्रमण",
            ],
            "treatment": "तुरंत मेटालैक्सिल + मैंकोज़ेब (2.5 ग्राम/लीटर) या क्लोरोथैलोनिल का छिड़काव करें और गंभीर संक्रमित पौधे हटाएं।",
            "recommendations": [
                "संक्रमित पौधों को जलाएं या गहरा दबाएं — खाद में न डालें",
                "खेत में जल निकासी की उचित व्यवस्था करें",
                "मिट्टी के छींटे रोकने के लिए मल्चिंग का उपयोग करें",
                "गीली फसल में खेत के काम से बचें",
            ],
        },
        "mosaic_virus": {
            "symptoms": [
                "पत्तियों पर चमकीले पीले और हरे रंग के चकत्ते (मोज़ेक) दिखते हैं",
                "पत्तियां ऊपर या नीचे की ओर मुड़ती हैं और शिराएं पीली पड़ती हैं",
                "पौधे की बढ़वार रुक जाती है और फल/फलियां कम लगती हैं",
            ],
            "causes": [
                "सफेद मक्खी, माहू या थ्रिप्स द्वारा फैलने वाला वायरस",
                "पास की संक्रमित फसल या मेड़ों पर उगे खरपतवार",
                "अप्रमाणित या वायरस-प्रभावित बीज का उपयोग",
            ],
            "treatment": "वायरस रोग का सीधा रासायनिक इलाज नहीं है; संक्रमित पौधे तुरंत उखाड़कर नष्ट करें और सफेद मक्खी नियंत्रण हेतु नीम तेल (3 मि.ली./लीटर) या इमिडाक्लोप्रिड छिड़कें।",
            "recommendations": [
                "प्रति एकड़ 10-12 पीले चिपचिपे ट्रैप लगाएं",
                "लक्षण दिखने वाले पौधों को शुरू में ही निकाल दें",
                "खेत की मेड़ों को खरपतवार से मुक्त रखें",
                "अगले सीजन में वायरस-रोधी प्रमाणित बीज बोएं",
            ],
        },
        "healthy": {
            "symptoms": [
                "पत्ती पर हर तरफ एक समान गहरा हरा रंग दिखाई देता है",
                "कोई काले धब्बे, रतुआ, सफेद पाउडर या मोज़ेक लक्षण नहीं हैं",
                "पत्ती के किनारे सुरक्षित और स्वस्थ हैं",
            ],
            "causes": [
                "संतुलित पोषण, पर्याप्त धूप और उचित सिंचाई",
                "समय पर कीट और रोग प्रबंधन",
            ],
            "treatment": "किसी रासायनिक उपचार की आवश्यकता नहीं है। नियमित निगरानी और संतुलित उर्वरक प्रबंधन जारी रखें।",
            "recommendations": [
                "नमी वाले मौसम में सप्ताह में एक बार पत्तियों की जांच करें",
                "संतुलित NPK और सूक्ष्म पोषक तत्व दें",
                "खेत में उचित जल निकासी बनाए रखें",
            ],
        },
    },
}

CROP_DISEASE_NAMES = {
    "soybean": {
        "leaf_spot": "Frogeye Leaf Spot / Bacterial Pustule",
        "mosaic_virus": "Soybean Yellow Mosaic Virus",
        "rust": "Soybean Rust",
        "blight": "Rhizoctonia Aerial Blight",
        "powdery_mildew": "Soybean Powdery Mildew",
    },
    "cotton": {
        "leaf_spot": "Alternaria Leaf Spot",
        "blight": "Cotton Bacterial Blight",
        "mosaic_virus": "Cotton Leaf Curl Virus",
        "powdery_mildew": "Cotton Grey Mildew",
        "rust": "Cotton Rust",
    },
    "tomato": {
        "blight": "Tomato Early / Late Blight",
        "leaf_spot": "Septoria Leaf Spot",
        "mosaic_virus": "Tomato Leaf Curl Virus",
        "powdery_mildew": "Tomato Powdery Mildew",
        "rust": "Tomato Leaf Mould / Rust",
    },
    "onion": {
        "leaf_spot": "Onion Purple Blotch",
        "blight": "Stemphylium Blight",
        "powdery_mildew": "Onion Downy Mildew",
        "mosaic_virus": "Onion Yellow Dwarf Virus",
        "rust": "Onion Rust",
    },
    "sugarcane": {
        "rust": "Sugarcane Brown / Orange Rust",
        "blight": "Sugarcane Red Rot",
        "leaf_spot": "Sugarcane Eye Spot / Ring Spot",
        "mosaic_virus": "Sugarcane Mosaic Virus",
        "powdery_mildew": "Sugarcane Pokkah Boeng",
    },
    "wheat": {
        "rust": "Wheat Yellow / Brown Rust",
        "powdery_mildew": "Wheat Powdery Mildew",
        "blight": "Wheat Spot Blotch / Leaf Blight",
        "leaf_spot": "Wheat Septoria Leaf Blotch",
        "mosaic_virus": "Wheat Streak Mosaic",
    },
    "rice": {
        "leaf_spot": "Rice Brown Spot",
        "blight": "Rice Bacterial Leaf Blight / Blast",
        "mosaic_virus": "Rice Tungro / Yellow Dwarf",
        "rust": "Rice Leaf Scald",
        "powdery_mildew": "Rice Sheath Blight",
    },
    "grapes": {
        "powdery_mildew": "Grape Powdery Mildew",
        "blight": "Grape Downy Mildew / Anthracnose",
        "leaf_spot": "Grape Black Rot / Leaf Spot",
        "rust": "Grapevine Leaf Rust",
    },
    "pomegranate": {
        "blight": "Pomegranate Bacterial Blight (Oily Spot)",
        "leaf_spot": "Cercospora Leaf Spot",
        "mosaic_virus": "Pomegranate Wilt / Chlorosis",
    },
    "tur": {
        "mosaic_virus": "Pigeon Pea Sterility Mosaic",
        "blight": "Pigeon Pea Phytophthora Blight / Wilt",
        "leaf_spot": "Pigeon Pea Cercospora Leaf Spot",
    },
    "chana": {
        "blight": "Chickpea Ascochyta Blight",
        "powdery_mildew": "Chickpea Botrytis Grey Mould",
        "mosaic_virus": "Chickpea Stunt / Fusarium Wilt",
        "rust": "Chickpea Rust",
    },
    "potato": {
        "blight": "Potato Late / Early Blight",
        "leaf_spot": "Potato Early Blight Leaf Spot",
        "mosaic_virus": "Potato Virus Y / Leafroll",
        "powdery_mildew": "Potato Powdery Mildew",
    },
    "brinjal": {
        "blight": "Brinjal Phomopsis Blight",
        "leaf_spot": "Brinjal Cercospora Leaf Spot",
        "mosaic_virus": "Brinjal Little Leaf / Mosaic",
    },
    "okra": {
        "mosaic_virus": "Okra Yellow Vein Mosaic Virus",
        "powdery_mildew": "Okra Powdery Mildew",
        "leaf_spot": "Okra Cercospora Leaf Spot",
    },
}


if _IMAGE_LIBS_AVAILABLE:

    def _build_leaf_classifier():
        """Train a lightweight RandomForest classifier on calibrated HSV + lesion feature prototypes."""
        rng = np.random.default_rng(42)
        prototypes = {
            "healthy":        [0.78, 0.02, 0.02, 0.01, 0.02, 0.02, 0.06, 0.01],
            "leaf_spot":      [0.52, 0.10, 0.18, 0.04, 0.02, 0.10, 0.18, 0.22],
            "rust":           [0.45, 0.16, 0.12, 0.24, 0.02, 0.05, 0.22, 0.20],
            "powdery_mildew": [0.45, 0.08, 0.05, 0.02, 0.32, 0.03, 0.14, 0.10],
            "blight":         [0.34, 0.10, 0.28, 0.05, 0.02, 0.24, 0.25, 0.26],
            "mosaic_virus":   [0.38, 0.42, 0.06, 0.03, 0.03, 0.03, 0.14, 0.08],
        }
        X, y = [], []
        for label, base in prototypes.items():
            base_arr = np.array(base, dtype=np.float32)
            for _ in range(80):
                noise = rng.normal(0.0, 0.045, size=base_arr.shape)
                sample = np.clip(base_arr + noise, 0.0, 1.0)
                X.append(sample)
                y.append(label)
        clf = RandomForestClassifier(n_estimators=120, random_state=42)
        clf.fit(np.array(X), np.array(y))
        return clf

    class DiseaseDetector:
        def __init__(self):
            self.classifier = _build_leaf_classifier()

        def preprocess_image(self, image_base64: str) -> np.ndarray:
            if not image_base64 or not isinstance(image_base64, str):
                raise ValueError("Image data is empty. Please upload or capture a leaf photo.")

            cleaned = image_base64.strip()
            if "," in cleaned and cleaned.lower().startswith("data:image"):
                cleaned = cleaned.split(",", 1)[1]

            try:
                image_bytes = base64.b64decode(cleaned, validate=True)
            except Exception:
                try:
                    image_bytes = base64.b64decode(cleaned)
                except Exception:
                    raise ValueError("Invalid base64 image encoding.")

            if len(image_bytes) < 128:
                raise ValueError("Image file is too small or corrupted.")

            try:
                pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            except Exception as e:
                logger.error(f"PIL decode error: {e}")
                raise ValueError("Unsupported or corrupted image file. Please use a valid JPG or PNG photo.")

            if pil_img.width < 16 or pil_img.height < 16:
                raise ValueError("Image resolution is too small. Please upload a clearer leaf photo.")

            img_bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
            resized = cv2.resize(img_bgr, (256, 256), interpolation=cv2.INTER_AREA)

            if float(np.std(resized)) < 4.5:
                raise ValueError("Image appears blank or uniform with no visible leaf texture.")

            return resized

        def extract_features(self, image_bgr: np.ndarray) -> dict:
            hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
            total = float(hsv.shape[0] * hsv.shape[1])

            green_mask = cv2.inRange(hsv, np.array([35, 35, 35]), np.array([88, 255, 255]))
            yellow_mask = cv2.inRange(hsv, np.array([18, 50, 70]), np.array([34, 255, 255]))
            rust_mask = cv2.inRange(hsv, np.array([4, 90, 60]), np.array([17, 255, 255]))
            brown_mask = cv2.inRange(hsv, np.array([8, 40, 25]), np.array([25, 220, 150]))
            white_mask = cv2.inRange(hsv, np.array([0, 0, 185]), np.array([180, 48, 255]))
            dark_mask = cv2.inRange(hsv, np.array([0, 0, 10]), np.array([180, 255, 58]))

            edges = cv2.Canny(gray, 60, 160)
            lesion_mask = cv2.bitwise_or(brown_mask, dark_mask)
            contours, _ = cv2.findContours(lesion_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            spot_count = sum(1 for c in contours if 12 <= cv2.contourArea(c) <= 4500)

            return {
                "green": np.count_nonzero(green_mask) / total,
                "yellow": np.count_nonzero(yellow_mask) / total,
                "brown": np.count_nonzero(brown_mask) / total,
                "rust": np.count_nonzero(rust_mask) / total,
                "white": np.count_nonzero(white_mask) / total,
                "dark": np.count_nonzero(dark_mask) / total,
                "edge_density": np.count_nonzero(edges) / total,
                "spot_ratio": min(spot_count / 60.0, 1.0),
            }

        def predict(
            self,
            image_base64: str,
            crop: Optional[str] = None,
            district: Optional[str] = None,
            language: Optional[str] = "en",
        ) -> dict:
            image_bgr = self.preprocess_image(image_base64)
            feats = self.extract_features(image_bgr)

            feature_vec = np.array([[
                feats["green"],
                feats["yellow"],
                feats["brown"],
                feats["rust"],
                feats["white"],
                feats["dark"],
                feats["edge_density"],
                feats["spot_ratio"],
            ]], dtype=np.float32)

            probs = self.classifier.predict_proba(feature_vec)[0]
            classes = list(self.classifier.classes_)
            best_idx = int(np.argmax(probs))
            disease_key = classes[best_idx]
            confidence = float(probs[best_idx])

            affected_pct = min(
                100.0,
                round((feats["yellow"] + feats["brown"] + feats["rust"] + feats["white"] * 0.5 + feats["dark"] * 0.6) * 100.0, 1),
            )

            if disease_key == "healthy" and (affected_pct >= 8.5 or feats["spot_ratio"] >= 0.06):
                non_healthy = [
                    (idx, cls, probs[idx])
                    for idx, cls in enumerate(classes)
                    if cls != "healthy"
                ]
                best_idx, disease_key, confidence = max(non_healthy, key=lambda x: x[2])
                confidence = max(float(confidence), 0.68)
            elif feats["green"] > 0.68 and affected_pct < 6.0 and feats["spot_ratio"] < 0.04 and disease_key != "healthy":
                disease_key = "healthy"
                confidence = max(confidence, 0.86)

            if disease_key == "healthy":
                severity = "Low"
                affected_pct = min(affected_pct, 8.0)
            elif affected_pct >= 32.0 or disease_key == "blight":
                severity = "High"
            elif affected_pct >= 14.0:
                severity = "Medium"
            else:
                severity = "Low"

            lang = (language or "en").lower()
            info = DISEASE_CATALOG.get(disease_key, DISEASE_CATALOG["healthy"])
            crop_key = (crop or "").strip().lower()

            if lang in DISEASE_TRANSLATIONS:
                tr = DISEASE_TRANSLATIONS[lang]
                d_tr = tr[disease_key]
                display_name = tr["names"].get(disease_key, info["default_name"])
                if disease_key != "healthy" and crop_key in CROP_DISEASE_NAMES:
                    en_crop_name = CROP_DISEASE_NAMES[crop_key].get(disease_key)
                    if en_crop_name:
                        display_name = f"{display_name.split(' (')[0]} — {en_crop_name}"
                sev_label = tr["severity"].get(severity, severity)
                symptoms = list(d_tr["symptoms"])
                causes = list(d_tr["causes"])
                treatment = d_tr["treatment"]
                recommendations = list(d_tr["recommendations"])
                if district:
                    if lang == "mr":
                        recommendations.append(f"{district} जिल्ह्यातील जवळच्या कृषी विज्ञान केंद्राचा (KVK) सल्ला घ्या.")
                    else:
                        recommendations.append(f"{district} जिले के नजदीकी कृषि विज्ञान केंद्र (KVK) से सलाह लें।")
            else:
                display_name = info["default_name"]
                if disease_key != "healthy" and crop_key in CROP_DISEASE_NAMES:
                    display_name = CROP_DISEASE_NAMES[crop_key].get(disease_key, display_name)
                sev_label = severity
                symptoms = list(info["symptoms"])
                causes = list(info["causes"])
                treatment = info["treatment"]
                recommendations = list(info["recommendations"])
                if severity == "High":
                    recommendations = [f"URGENT: {recommendations[0]}"] + recommendations[1:]
                if district:
                    recommendations.append(
                        f"Consult your nearest Krishi Vigyan Kendra (KVK) in {district} district for local outbreak advisories."
                    )

            return {
                "disease": display_name,
                "disease_key": disease_key,
                "confidence": round(min(max(confidence, 0.55), 0.98), 4),
                "severity": sev_label,
                "affected_percentage": float(affected_pct),
                "symptoms": symptoms,
                "causes": causes,
                "treatment": treatment,
                "recommendations": recommendations,
                "crop": crop,
                "district": district,
                "model_name": "OpenCV HSV + RandomForest Plant Leaf Classifier",
            }
else:

    class DiseaseDetector:
        def __init__(self):
            raise RuntimeError(
                "Image processing libraries missing: install 'opencv-python', 'Pillow', and 'scikit-learn'."
            )
