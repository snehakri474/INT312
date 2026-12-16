package com.cinematch.mapreduce;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;

/**
 * Job 3 Reducer: Retains at most the Top-K highest-similarity neighbors per movie,
 * deterministically ordered by (-similarity, -coRatingCount, neighborId).
 */
public class TopKReducer extends Reducer<IntWritable, Text, IntWritable, Text> {

    private static final class NeighborEdge {
        final int neighborId;
        final double similarity;
        final long count;

        NeighborEdge(int neighborId, double similarity, long count) {
            this.neighborId = neighborId;
            this.similarity = similarity;
            this.count = count;
        }
    }

    private final Text outEdge = new Text();
    private int topK = 50;

    @Override
    protected void setup(Context context) {
        topK = context.getConfiguration().getInt("cinematch.top.k", 50);
    }

    @Override
    protected void reduce(IntWritable movieId, Iterable<Text> values, Context context)
            throws IOException, InterruptedException {
        List<NeighborEdge> neighbors = new ArrayList<>();
        for (Text val : values) {
            String[] parts = val.toString().split(",");
            if (parts.length != 3) {
                continue;
            }
            try {
                int nbrId = Integer.parseInt(parts[0].trim());
                double sim = Double.parseDouble(parts[1].trim());
                long count = Long.parseLong(parts[2].trim());
                neighbors.add(new NeighborEdge(nbrId, sim, count));
            } catch (NumberFormatException ignored) {
                // Skip malformed entry
            }
        }

        if (neighbors.isEmpty()) {
            return;
        }

        Collections.sort(neighbors, new Comparator<NeighborEdge>() {
            @Override
            public int compare(NeighborEdge a, NeighborEdge b) {
                int cmpSim = Double.compare(b.similarity, a.similarity);
                if (cmpSim != 0) {
                    return cmpSim;
                }
                int cmpCnt = Long.compare(b.count, a.count);
                if (cmpCnt != 0) {
                    return cmpCnt;
                }
                return Integer.compare(a.neighborId, b.neighborId);
            }
        });

        int limit = (topK > 0) ? Math.min(topK, neighbors.size()) : neighbors.size();
        for (int i = 0; i < limit; i++) {
            NeighborEdge edge = neighbors.get(i);
            outEdge.set(String.format(Locale.US, "%d,%.6f,%d", edge.neighborId, edge.similarity, edge.count));
            context.write(movieId, outEdge);
        }
    }
}
