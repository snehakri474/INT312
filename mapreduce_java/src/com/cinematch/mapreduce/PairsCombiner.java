package com.cinematch.mapreduce;

import java.io.IOException;
import java.util.Locale;

import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;

/**
 * Job 2 Combiner: Aggregates partial pairwise dot-product and norm sums locally
 * before the Hadoop shuffle phase to reduce network and disk I/O.
 */
public class PairsCombiner extends Reducer<Text, Text, Text, Text> {

    private final Text outStats = new Text();

    @Override
    protected void reduce(Text pairKey, Iterable<Text> values, Context context)
            throws IOException, InterruptedException {
        double sumProd = 0.0;
        double sumSqI = 0.0;
        double sumSqJ = 0.0;
        long sumCount = 0;

        for (Text val : values) {
            String[] parts = val.toString().split(",");
            if (parts.length != 4) {
                continue;
            }
            try {
                sumProd += Double.parseDouble(parts[0]);
                sumSqI += Double.parseDouble(parts[1]);
                sumSqJ += Double.parseDouble(parts[2]);
                sumCount += Long.parseLong(parts[3]);
            } catch (NumberFormatException ignored) {
                // Skip malformed entry
            }
        }

        if (sumCount > 0) {
            outStats.set(String.format(Locale.US, "%.6f,%.6f,%.6f,%d", sumProd, sumSqI, sumSqJ, sumCount));
            context.write(pairKey, outStats);
        }
    }
}
