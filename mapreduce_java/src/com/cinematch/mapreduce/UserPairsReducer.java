package com.cinematch.mapreduce;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;

/**
 * Job 1 Reducer: Groups all ratings by userId, subtracts the user's mean rating,
 * and emits canonical (movie_i < movie_j) co-rating statistics:
 *   key   = "movie_i|movie_j"
 *   value = "prod,sq_i,sq_j,1"
 */
public class UserPairsReducer extends Reducer<IntWritable, Text, Text, Text> {

    private static final class CenteredRating {
        final int movieId;
        final double centered;

        CenteredRating(int movieId, double centered) {
            this.movieId = movieId;
            this.centered = centered;
        }
    }

    private final Text outPairKey = new Text();
    private final Text outStats = new Text();
    private int maxItemsPerUser = 50;

    @Override
    protected void setup(Context context) {
        maxItemsPerUser = context.getConfiguration().getInt("cinematch.max.items.per.user", 50);
    }

    @Override
    protected void reduce(IntWritable userId, Iterable<Text> values, Context context)
            throws IOException, InterruptedException {
        Map<Integer, Double> userRatings = new HashMap<>();
        for (Text val : values) {
            String[] parts = val.toString().split(",");
            if (parts.length != 2) {
                continue;
            }
            try {
                int movieId = Integer.parseInt(parts[0].trim());
                double rating = Double.parseDouble(parts[1].trim());
                userRatings.put(movieId, rating);
            } catch (NumberFormatException ignored) {
                // Skip malformed entry
            }
        }

        int n = userRatings.size();
        if (n < 2) {
            return;
        }

        double sum = 0.0;
        for (double r : userRatings.values()) {
            sum += r;
        }
        double mean = sum / n;

        List<CenteredRating> centeredList = new ArrayList<>(n);
        boolean allZero = true;
        for (Map.Entry<Integer, Double> entry : userRatings.entrySet()) {
            double c = entry.getValue() - mean;
            if (Math.abs(c) >= 1e-12) {
                allZero = false;
            }
            centeredList.add(new CenteredRating(entry.getKey(), c));
        }

        if (allZero) {
            return;
        }

        // Bound quadratic pair explosion for ultra-prolific users deterministically
        if (maxItemsPerUser > 0 && centeredList.size() > maxItemsPerUser) {
            Collections.sort(centeredList, new Comparator<CenteredRating>() {
                @Override
                public int compare(CenteredRating a, CenteredRating b) {
                    int cmp = Double.compare(Math.abs(b.centered), Math.abs(a.centered));
                    return (cmp != 0) ? cmp : Integer.compare(a.movieId, b.movieId);
                }
            });
            centeredList = new ArrayList<>(centeredList.subList(0, maxItemsPerUser));
        }

        // Canonical ascending movieId order ensures movie_i < movie_j
        Collections.sort(centeredList, new Comparator<CenteredRating>() {
            @Override
            public int compare(CenteredRating a, CenteredRating b) {
                return Integer.compare(a.movieId, b.movieId);
            }
        });

        int len = centeredList.size();
        for (int i = 0; i < len; i++) {
            CenteredRating itemI = centeredList.get(i);
            double sqI = itemI.centered * itemI.centered;
            for (int j = i + 1; j < len; j++) {
                CenteredRating itemJ = centeredList.get(j);
                double sqJ = itemJ.centered * itemJ.centered;
                if (sqI == 0.0 && sqJ == 0.0) {
                    continue;
                }
                double prod = itemI.centered * itemJ.centered;
                outPairKey.set(itemI.movieId + "|" + itemJ.movieId);
                outStats.set(String.format(Locale.US, "%.6f,%.6f,%.6f,1", prod, sqI, sqJ));
                context.write(outPairKey, outStats);
            }
        }
    }
}
