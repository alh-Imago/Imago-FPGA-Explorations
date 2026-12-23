# Sensor job EMA v1 (build wfsens3): low-pass filter of one sensorpack word per job, state kept in the window between jobs.
# Inputs : word 0 = the sensorpack word {id [31:28], protocol [27:25], 0 [24], counts [23:0] signed}; word 1 = Y (the filter state, counts x 16); word 2 = n (0 = no sample yet, else 1).
# The shift (the filter's time constant, alpha = 1/2**shift) is the job's ARG, header word 6 of the window.
# Output : word 0 = the answer {top byte of the input word, y [23:0]} with y = (Y + 8) >> 4 (the filtered counts, rounded); words 1, 2 = the new Y and n (the batch script copies them back to the input words 1, 2).
# Math   : X = x * 16 (x = the 24-bit counts, sign extended); first sample: Y = X; later: Y = Y + ((X - Y) >> shift) with an arithmetic shift. RV32I only (sra, sub, add, shifts), no multiply.
main:
  push ra
  call lib_io_in
  mv a7,a0
  call lib_io_out
  mv a6,a0
  lw a2,0(a7)
  slli a3,a2,8
  srai a3,a3,8
  slli a3,a3,4
  lw a4,4(a7)
  lw a5,8(a7)
  li t0,0x10000
  lw t3,24(t0)
  beqz a5,first
  sub t1,a3,a4
  sra t1,t1,t3
  add a4,a4,t1
  j upd
first:
  mv a4,a3
upd:
  li a5,1
  addi t1,a4,8
  srai t1,t1,4
  slli t1,t1,8
  srli t1,t1,8
  srli t2,a2,24
  slli t2,t2,24
  or t1,t1,t2
  sw t1,0(a6)
  sw a4,4(a6)
  sw a5,8(a6)
  li a0,3
  call lib_io_done
  li a0,3
  j end
end:
  pop ra
  ret
