"""Signal graphs: typed wiring between inputs, state and outputs (ADR-0031).

Import direction: ``config`` <- ``graph`` <- ``mapping``/``pipeline``.  This
package never imports the mapping engine or the client; they are reached
through the ``GraphSinks`` protocol.
"""
