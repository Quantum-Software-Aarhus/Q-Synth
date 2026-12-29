# Jaco van de Pol, Dec 2026, Aarhus

import time
from typing import Iterator, Optional
from collections import namedtuple
import rustworkx as rx

from qiskit import QuantumCircuit
from qsynth.Synthesizers.interfaces.circuit_synthesis_method import CircuitSynthesisMethod
from qsynth.Synthesizers.disable_unused_qubits_synthesizer import UnusedQubitsDisabled
from qsynth.Utilities.result import MappingResult
from qsynth.Utilities.coupling_graph import CouplingGraph
from qsynth.Utilities.circuit_utils import add_trailing_swaps, remove_zero_cost_swaps
from qsynth.LayoutSynthesis.CountOptimal.circuit_utils import gate_get_qubit
from qsynth.Utilities.print_utils import print_optimization_complete, print_no_plan_found, print_result_and_stats

# TODO: divide timeout period

'''
Split a circuit into horizontal slices.
Each horizontal slice will be synthesized independently by the base synthesizer.
Use allow_ancillary_qubits=False to reduce the number of qubits per slice.

'''
class HorizontalSlicer(CircuitSynthesisMethod):
    def __init__(
            self,
            base_synthesizer: CircuitSynthesisMethod,
            allow_ancillary_qubits: bool = False,
            verbose: int = -1,
    ):
        super().__init__(base_synthesizer.output_qubit_permute)
        self.verbose = verbose
        self.allow_ancillary_qubits = allow_ancillary_qubits
        if self.allow_ancillary_qubits:
            self.base_synthesizer = base_synthesizer
        else:
            self.base_synthesizer = UnusedQubitsDisabled(base_synthesizer)

    '''
    Support the same gates as the base synthesizer.
    '''
    def gate_set_includes(self, gate) -> bool:
        return self.base_synthesizer.gate_set_includes(gate)

    def get_circuit_hardness(self, circuit: QuantumCircuit) -> tuple:
        """
        TODO: maybe return the hardest component?
        """
        return circuit.num_qubits, circuit.size()

    def run(self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph] = None,
            timeout: Optional[int | float] = 600,
            bound_value: Optional[int] = None
    ) -> MappingResult:

        self.check_parameters(circuit, coupling_graph, timeout, bound_value)
        start_time = time.perf_counter()
        slices = list(self.get_horizontal_slices(circuit))
        if self.verbose >= 0:
            print(f"Horizontal slicing on {len(slices)} slices.")
        valid_solution = [False] * len(slices)  # track for which slices a plan is found
        timed_out_slices = list(range(len(slices)))  # initial: pretend all slices timed out

        while True: # repeat while there are slices to do and some time remains
            time_left = None if timeout is None else timeout - (time.perf_counter() - start_time)
            if not timed_out_slices or (time_left is not None and time_left < 0.01):
                break
            slices_todo, timed_out_slices = timed_out_slices, []
            slice_timeout = None if time_left is None else time_left / len(slices_todo)
            for slice_id in slices_todo:
                if self.verbose >= 1:
                    print(f"Horizontal slice {slice_id+1}/{len(slices)} for {slice_timeout:.2f} seconds.")                
                result = self.base_synthesizer.run(
                    slices[slice_id],
                    coupling_graph,
                    slice_timeout,
                    bound_value
                )
                add_trailing_swaps(result.circuit, result.final_mapping)
                slices[slice_id] = result.circuit
                if result.timed_out:
                    timed_out_slices.append(slice_id)
                if not result.no_plan_found:
                    valid_solution[slice_id] = True

        optimal_circuit = QuantumCircuit(circuit.num_qubits)
        for s in slices:
            optimal_circuit.compose(s, inplace=True)

        if self.base_synthesizer.output_qubit_permute:
            # we remove zero-cost swaps, mapping can change with swap removal:
            optimal_circuit, post_mapping = remove_zero_cost_swaps(optimal_circuit, circuit.num_qubits)
        else:
            post_mapping = None

        no_plan_found = not all(valid_solution)
        if no_plan_found:
            print_no_plan_found(self.verbose)

        timed_out = len(timed_out_slices) > 0
        if self.verbose >= 0 and timed_out:
            print(f"Horizontal slicing timed out on {len(timed_out_slices)}/{len(slices)} slices.")
        elif not no_plan_found:
            print_optimization_complete(self.verbose)
        return MappingResult(circuit=optimal_circuit, final_mapping=post_mapping, timed_out=timed_out, no_plan_found=no_plan_found)


    def get_horizontal_slices(self, circuit: QuantumCircuit) -> Iterator[QuantumCircuit]:
        graph = rx.PyGraph()
        graph.add_nodes_from(range(circuit.num_qubits))
        for gate in circuit:
            if len(gate.qubits) == 2:
                q0 = gate_get_qubit(gate, 0)
                q1 = gate_get_qubit(gate, 1)
                graph.add_edge(q0, q1, None)
            elif len(gate.qubits) != 1:
                raise ValueError("Only 1- and 2-qubit gates are supported by HorizontalSlicer.")
        for c in rx.connected_components(graph):
            subcircuit = QuantumCircuit(circuit.num_qubits)
            for gate in circuit:
                if gate_get_qubit(gate, 0) in c:
                    subcircuit.append(gate)
            if subcircuit.size() > 0:
                yield subcircuit

    def check_parameters(
            self,
            circuit: QuantumCircuit,
            coupling_graph: Optional[CouplingGraph],
            timeout: Optional[int | float],
            bound_value: Optional[int]
    ):
        if bound_value is not None:
            raise ValueError("Bound value is not supported by HorizontalSlicer.")
        if coupling_graph is not None and self.base_synthesizer.output_qubit_permute:
            raise ValueError(
                f"Horizontal slicing does not support running with both layout restrictions and qubit permutation (W+R).")
