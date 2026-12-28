import pytest

from qiskit import QuantumCircuit
from qsynth.Synthesizers.cnot_synthesizer import CnotSynthesizer
from qsynth.Synthesizers.horizontal_slicer import HorizontalSlicer
from qsynth.Utilities.result import MappingResult
from qsynth import is_equivalent

def test_get_horizontal_slices():
    # Create a circuit with 3 components
    circuit = QuantumCircuit(5)
    # slice 1
    circuit.cx(0, 1)
    circuit.h(0)
    circuit.cx(1, 0)
    # slice 2
    circuit.cx(2, 3)
    circuit.x(3)
    # slice 3
    circuit.t(4)

    # Create a HorizontalSlicer instance with a CnotSynthesizer
    cnot_synthesizer = CnotSynthesizer()
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)

    # Get the horizontal slices of the circuit
    slices = list(horizontal_slicer.get_horizontal_slices(circuit))

    # Assert that the number of slices is correct
    assert len(slices) == 3

    # Assert that the slices have the correct number of gates
    # TODO: this assumes a particular order of the slices.
    assert slices[0].size() == 3
    assert slices[1].size() == 2
    assert slices[2].size() == 1
 
def test_run():
    # Create a circuit with 2 components
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(1, 0)
    circuit.cx(0, 1) # slice cannot be reduced
    circuit.cx(2,3)
    circuit.cx(2,3) # slice can be reduced

    # Create a HorizontalSlicer instance with a CnotSynthesizer
    cnot_synthesizer = CnotSynthesizer()
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)

    result = horizontal_slicer.run(circuit)
    assert result.circuit.size() == 3
    assert is_equivalent(circuit, result)

def test_run_ancillas():
    # Create a circuit with 3 components
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(1, 0)
    circuit.cx(0, 1) # slice cannot be reduced
    circuit.cx(2,3)
    circuit.cx(2,3) # slice can be reduced

    # Create a HorizontalSlicer instance with a CnotSynthesizer
    cnot_synthesizer = CnotSynthesizer()
    print("test")
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer, allow_ancillary_qubits=True)

    result = horizontal_slicer.run(circuit)
    assert result.circuit.size() == 3
    assert is_equivalent(circuit, result)
