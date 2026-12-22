import 'public_api.dart';

Future<bool> checkHealth({String base = apiBase}) async {
  final data = await readPublicJson('/api/health/', base: base);
  return data?['service'] == 'rokan' && data?['status'] == 'ok';
}
