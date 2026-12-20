"""Een verzonnen maar volledig rapport, met de velden van een echte batterij."""

from copy import deepcopy
from typing import Any

BASIS: dict[str, Any] = {
    "sn": "TEST00000000001",
    "version": 4,
    "product": "solarFlow4000MixAC+",
    "properties": {
        "packInputPower": 0,
        "outputPackPower": 0,
        "outputHomePower": 0,
        "electricLevel": 50,
        "gridInputPower": 0,
        "solarInputPower": 0,
        "pass": 0,
        "socStatus": 0,
        "hyperTmp": 2971,
        "gridOffPower": 0,
        "BatVolt": 2589,
        "socLimit": 0,
        "faultLevel": 1,
        "acMode": 2,
        "inputLimit": 0,
        "outputLimit": 0,
        "socSet": 1000,
        "minSoc": 100,
        "gridReverse": 2,
        "inverseMaxPower": 4000,
        "gridOffMode": 2,
        "smartMode": 0,
        "chargeMaxLimit": 4000,
        "pvacSwitch": 0,
        "packNum": 1,
        "rssi": -48,
        "is_error": 0,
    },
    "packData": [
        {
            "sn": "TESTPACK0000001",
            "packType": 70,
            "socLevel": 50,
            "state": 0,
            "power": 0,
            "maxTemp": 2850,
            "totalVol": 2584,
            "maxVol": 323,
            "minVol": 322,
        }
    ],
}


def rapport_json(pack: dict[str, Any] | None = None, **velden: Any) -> dict[str, Any]:
    """Het basisrapport met andere waarden voor de genoemde velden."""
    data = deepcopy(BASIS)
    data["properties"].update(velden)
    data["packData"][0].update(pack or {})
    return data
