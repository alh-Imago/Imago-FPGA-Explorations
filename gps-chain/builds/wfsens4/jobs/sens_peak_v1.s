# Sensor job PEAK v1 (build wfsens3): peak hold with slow decay of one sensorpack word per job, state kept in the window between jobs.
# Inputs : word 0 = the sensorpack word (as in sens_ema_v1.s); word 1 = P (the held peak, counts); word 2 = n (0 = no sample yet, else 1).
# Output : word 0 = the answer {top byte of the input word, P [23:0]}; words 1, 2 = the new P and n (copied back by the batch script).
# Math   : x = the 24-bit counts sign extended; first sample: P = x; later: D = P - (P >> 6) (arithmetic shift: the held peak falls by 1/64 per sample), P = x if x >= D else D.
main:
  push ra
  call lib_io_in
  mv a7,a0
  call lib_io_out
  mv a6,a0
  lw a2,0(a7)
  slli a3,a2,8
  srai a3,a3,8
  lw a4,4(a7)
  lw a5,8(a7)
  beqz a5,first
  srai t1,a4,6
  sub t1,a4,t1
  bge a3,t1,take
  mv a4,t1
  j upd
take:
  mv a4,a3
  j upd
first:
  mv a4,a3
upd:
  li a5,1
  slli t1,a4,8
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
