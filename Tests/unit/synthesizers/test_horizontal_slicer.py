import pytest

from qiskit import QuantumCircuit
from qsynth import CnotSynthesizer, HorizontalSlicer, is_equivalent, is_compatible_with_coupling_graph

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

def test_run_qubit_permute():
    # Create a circuit with 2 components
    circuit = QuantumCircuit(4)
    circuit.cx(0, 1)
    circuit.cx(1, 0)
    circuit.cx(0, 1) # slice can be reduced => swap 0 and 1
    circuit.cx(2,3)
    circuit.cx(2,3) # slice can be reduced

    # Create a HorizontalSlicer instance with a CnotSynthesizer
    cnot_synthesizer = CnotSynthesizer(output_qubit_permute=True)
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)

    result = horizontal_slicer.run(circuit)
    assert result.circuit.size() == 0
    assert result.final_mapping[0] == 1
    assert is_equivalent(circuit, result)

def test_platform_permutation():
    circuit = QuantumCircuit(1)
    coupling_graph = [[0, 1], [1, 0]]
    cnot_synthesizer = CnotSynthesizer(output_qubit_permute=True)
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)
    with pytest.raises(ValueError, match="Horizontal slicing does not support"):
        horizontal_slicer.run(circuit, coupling_graph)

def mixed_circuit():
    circuit = QuantumCircuit(5)
    # two independen but interleaved cnot sequences
    circuit.cx(0,2)
    circuit.cx(1,3)
    circuit.cx(2,4)
    circuit.cx(3,1)
    circuit.cx(0,2)
    circuit.cx(1,3)
    circuit.cx(2,4)
    circuit.cx(3,1)
    return circuit
    
def test_mixed_circuit():
    circuit = mixed_circuit()
    cnot_synthesizer = CnotSynthesizer()
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)
    result = horizontal_slicer.run(circuit)
    assert result.circuit.size() == 3
    assert is_equivalent(circuit, result)

def test_mixed_circuit_permute():
    circuit = mixed_circuit()
    cnot_synthesizer = CnotSynthesizer(output_qubit_permute=True)
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)
    result = horizontal_slicer.run(circuit)
    assert result.circuit.size() == 2
    assert result.final_mapping[1] == 3
    assert is_equivalent(circuit, result)

def test_mixed_circuit_platform():
    circuit = mixed_circuit()
    coupling_graph = [[0, 2], [2,0], [2, 4], [4,2], [1, 3], [3,1]]
    cnot_synthesizer = CnotSynthesizer()
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)
    result = horizontal_slicer.run(circuit, coupling_graph)
    assert result.circuit.size() == 6
    assert is_equivalent(circuit, result)

def test_timeout_unsolvable():

    # Note: this is an unsolvable synthesis problem.
    circuit = QuantumCircuit(7)
    circuit.cx(0,1)
    circuit.cx(1,2)
    circuit.cx(2,3)
    circuit.cx(3,4) # need 5 qubits here to bypass the timeout bypass
    circuit.cx(5,6)
    circuit.cx(6,5)
    circuit.cx(5,6)
    circuit.cx(6,5)
    coupling_graph = [[5,6], [6,5]]
    
    cnot_synthesizer = CnotSynthesizer()
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)
    result = horizontal_slicer.run(circuit, coupling_graph, timeout=0.02)
    assert result.timed_out
    assert is_equivalent(circuit, result)
    assert result.no_plan_found or is_compatible_with_coupling_graph(result.circuit, coupling_graph)

def test_timeout_solvable():

    # Note: this is a solvable synthesis problem, but it hopefully times out.
    circuit = QuantumCircuit(10)
    # slice 1
    circuit.cx(0,1)
    circuit.cx(1,2)
    circuit.cx(2,3)
    circuit.cx(3,4)
    # slice 2
    circuit.cx(5,6)
    circuit.cx(6,5)
    circuit.cx(5,6)
    circuit.cx(6,5)
    circuit.cx(6,7)
    circuit.cx(7,8)
    circuit.cx(8,9)
    coupling_graph = [ [a,a+1] for a in range(9)] + [[a+1,a] for a in range(9)]

    cnot_synthesizer = CnotSynthesizer()
    horizontal_slicer = HorizontalSlicer(cnot_synthesizer)
    result = horizontal_slicer.run(circuit, coupling_graph=coupling_graph, timeout=0.2)
    assert result.timed_out
    assert not result.no_plan_found
    assert is_equivalent(circuit, result)
    assert is_compatible_with_coupling_graph(result.circuit, coupling_graph)
