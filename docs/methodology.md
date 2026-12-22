# From byte frequencies to file size

## Why encode four inputs?

A fixed header can dominate a short file. To measure its effect, the experiment encodes the first 1 KiB, 1 MiB and 100 MiB of the [day stream](dataset.md), then the entire day. Each input gets its own code. The samples overlap and their byte frequencies differ, so size alone cannot explain changes in the results.

## What do the byte counts predict?

The first pass counts each byte value $i$. If it occurs $f_i$ times in $N$ bytes, its observed probability is $p_i=f_i/N$. Halving a probability adds one bit of information. The weighted average gives the zero-order entropy $H_0$ in bits per input byte.

$$
H_0 = \sum_{i:f_i>0} p_i \log_2(1/p_i), \qquad E = \frac{N H_0}{8}
$$

Dividing by eight converts the estimated total to bytes. This lower bound applies to the average length of a prefix code with one fixed codeword per byte value. A compressor that exploits byte order can beat this estimate.

## What does the encoder write?

The second pass replaces each byte with its Huffman codeword. A codeword of length $\ell_i$ contributes that many bits each time it occurs. The payload contains $B$ bits, with mean length $L$ and coding redundancy $R$ in bits per input byte.

$$
B=\sum_i f_i\ell_i, \qquad L=B/N, \qquad R=L-H_0
$$

For at least two distinct values, $0\le R<1$. Tie-breaking can change the encoded bytes but preserves the optimal payload length and thus the HUF1 file size.

## Where does the difference come from?

[HUF1](file-format.md) adds a 268-byte header and $P=(-B)\bmod 8$ padding bits. The measured file length $F$ must satisfy

$$
F=268+\frac{B+P}{8}, \qquad F-E=\frac{NR}{8}+268+\frac{P}{8}.
$$

The first term of the difference is already part of the payload. For the full day, coding redundancy contributed 2,151,201.24 bytes, metadata 268 bytes and padding two bits.

Relative deviation uses the estimate as its baseline, $100(F-E)/E$ percent. Storage savings use the input size, $100(1-F/N)$ percent. A zero denominator makes the corresponding percentage undefined.

[Byte counts and code lengths](../results/frequencies.csv) · [Measurements](../results/measurements.csv)
